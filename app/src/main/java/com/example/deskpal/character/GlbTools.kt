package com.example.deskpal.character

import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.sqrt

/** Reading, writing, merging and generating binary glTF (.glb) files, in plain Kotlin. */
object GlbTools {
    private const val MAGIC = 0x46546C67
    private const val JSON_CHUNK = 0x4E4F534A
    private const val BIN_CHUNK = 0x004E4942

    fun readGlb(b: ByteArray): Pair<JSONObject, ByteArray> {
        val bb = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN)
        require(b.size > 20 && bb.getInt(0) == MAGIC) { "That isn't a .glb file" }
        var off = 12
        var json: JSONObject? = null
        var bin = ByteArray(0)
        while (off + 8 <= b.size) {
            val len = bb.getInt(off)
            val type = bb.getInt(off + 4)
            off += 8
            if (type == JSON_CHUNK) json = JSONObject(String(b, off, len, Charsets.UTF_8))
            else if (type == BIN_CHUNK) bin = b.copyOfRange(off, off + len)
            off += len
        }
        return (json ?: throw IllegalArgumentException("The .glb has no JSON section")) to bin
    }

    /** Reads only the JSON header of a big file (cheap). */
    fun readJsonOnly(f: File): JSONObject = RandomAccessFile(f, "r").use { r ->
        val h = ByteArray(20)
        r.readFully(h)
        val bb = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN)
        require(bb.getInt(0) == MAGIC) { "That isn't a .glb file" }
        val j = ByteArray(bb.getInt(12))
        r.readFully(j)
        JSONObject(String(j, Charsets.UTF_8))
    }

    fun writeGlb(json: JSONObject, bin: ByteArray): ByteArray {
        var js = json.toString().toByteArray(Charsets.UTF_8)
        js += ByteArray((4 - js.size % 4) % 4) { 0x20 }
        val binPadded = bin + ByteArray((4 - bin.size % 4) % 4)
        val total = 12 + 8 + js.size + (if (bin.isNotEmpty()) 8 + binPadded.size else 0)
        val bb = ByteBuffer.allocate(total).order(ByteOrder.LITTLE_ENDIAN)
        bb.putInt(MAGIC).putInt(2).putInt(total)
        bb.putInt(js.size).putInt(JSON_CHUNK).put(js)
        if (bin.isNotEmpty()) bb.putInt(binPadded.size).putInt(BIN_CHUNK).put(binPadded)
        return bb.array()
    }

    fun animationNames(json: JSONObject): List<String> {
        val a = json.optJSONArray("animations") ?: return emptyList()
        return (0 until a.length()).map { a.getJSONObject(it).optString("name", "animation_$it") }
    }

    // ------------------------------------------------------------------------------------------
    // Merge animations from [extra] into [base] by matching bone (node) names.
    // Works best when both files come from the same skeleton (e.g. Mixamo characters/animations).
    // ------------------------------------------------------------------------------------------

    private fun compSize(c: Int) = when (c) { 5120, 5121 -> 1; 5122, 5123 -> 2; else -> 4 }
    private fun typeCount(t: String) = when (t) {
        "SCALAR" -> 1; "VEC2" -> 2; "VEC3" -> 3; "VEC4" -> 4; "MAT2" -> 4; "MAT3" -> 9; "MAT4" -> 16; else -> 1
    }

    /** Returns the merged file and how many animations were added. */
    fun mergeAnimations(baseBytes: ByteArray, extraBytes: ByteArray, label: String): Pair<ByteArray, Int> {
        val (bj, bbin) = readGlb(baseBytes)
        val (ej, ebin) = readGlb(extraBytes)
        val eAnims = ej.optJSONArray("animations") ?: return baseBytes to 0
        val eNodes = ej.optJSONArray("nodes") ?: return baseBytes to 0
        val bNodes = bj.optJSONArray("nodes") ?: throw IllegalArgumentException("The character has no bones to animate")

        fun key(n: String) = n.substringAfterLast(':').lowercase()
        val byName = HashMap<String, Int>()
        for (i in 0 until bNodes.length()) {
            val n = bNodes.getJSONObject(i).optString("name", "")
            if (n.isNotEmpty()) { byName.putIfAbsent(n, i); byName.putIfAbsent(key(n), i) }
        }

        val out = ByteArrayOutputStream()
        out.write(bbin)
        fun pad() { while (out.size() % 4 != 0) out.write(0) }
        val bAcc = bj.optJSONArray("accessors") ?: JSONArray().also { bj.put("accessors", it) }
        val bViews = bj.optJSONArray("bufferViews") ?: JSONArray().also { bj.put("bufferViews", it) }
        val bAnims = bj.optJSONArray("animations") ?: JSONArray().also { bj.put("animations", it) }
        val eAcc = ej.getJSONArray("accessors")
        val eViews = ej.getJSONArray("bufferViews")
        val cache = HashMap<Int, Int>()

        fun copyAccessor(ei: Int): Int = cache.getOrPut(ei) {
            val acc = eAcc.getJSONObject(ei)
            require(acc.has("bufferView") && !acc.has("sparse")) { "Unsupported animation data" }
            val bv = eViews.getJSONObject(acc.getInt("bufferView"))
            val count = acc.getInt("count")
            val comp = acc.getInt("componentType")
            val type = acc.getString("type")
            val elem = compSize(comp) * typeCount(type)
            val stride = bv.optInt("byteStride", 0)
            val start = bv.optInt("byteOffset", 0) + acc.optInt("byteOffset", 0)
            pad()
            val offset = out.size()
            if (stride == 0 || stride == elem) out.write(ebin, start, count * elem)
            else for (k in 0 until count) out.write(ebin, start + k * stride, elem)
            bViews.put(JSONObject().put("buffer", 0).put("byteOffset", offset).put("byteLength", count * elem))
            val na = JSONObject().put("bufferView", bViews.length() - 1)
                .put("componentType", comp).put("count", count).put("type", type)
            if (acc.has("min")) na.put("min", acc.get("min"))
            if (acc.has("max")) na.put("max", acc.get("max"))
            if (acc.optBoolean("normalized", false)) na.put("normalized", true)
            bAcc.put(na)
            bAcc.length() - 1
        }

        var added = 0
        for (ai in 0 until eAnims.length()) {
            val anim = eAnims.getJSONObject(ai)
            val samplers = anim.optJSONArray("samplers") ?: continue
            val channels = anim.optJSONArray("channels") ?: continue
            val newSamplers = JSONArray()
            val newChannels = JSONArray()
            val samplerMap = HashMap<Int, Int>()
            for (ci in 0 until channels.length()) {
                val ch = channels.getJSONObject(ci)
                val target = ch.getJSONObject("target")
                val path = target.optString("path")
                if (path == "weights" || !target.has("node")) continue
                val nodeName = eNodes.getJSONObject(target.getInt("node")).optString("name", "")
                val bi = byName[nodeName] ?: byName[key(nodeName)] ?: continue
                val si = ch.getInt("sampler")
                val ns = samplerMap.getOrPut(si) {
                    val s = samplers.getJSONObject(si)
                    newSamplers.put(
                        JSONObject().put("input", copyAccessor(s.getInt("input")))
                            .put("output", copyAccessor(s.getInt("output")))
                            .put("interpolation", s.optString("interpolation", "LINEAR"))
                    )
                    newSamplers.length() - 1
                }
                newChannels.put(
                    JSONObject().put("sampler", ns)
                        .put("target", JSONObject().put("node", bi).put("path", path))
                )
            }
            if (newChannels.length() == 0) continue
            val baseName = anim.optString("name", "").ifEmpty { if (eAnims.length() == 1) label else "$label ${ai + 1}" }
            bAnims.put(JSONObject().put("name", baseName).put("samplers", newSamplers).put("channels", newChannels))
            added++
        }
        if (added == 0) return baseBytes to 0

        pad()
        val buffers = bj.getJSONArray("buffers")
        buffers.getJSONObject(0).put("byteLength", out.size())
        return writeGlb(bj, out.toByteArray()) to added
    }

    // ------------------------------------------------------------------------------------------
    // Wavefront OBJ -> GLB (geometry only; colours/textures from .mtl are not used)
    // ------------------------------------------------------------------------------------------

    private class FloatBuf {
        var a = FloatArray(1024)
        var n = 0
        fun add(v: Float) { if (n == a.size) a = a.copyOf(n * 2); a[n++] = v }
        fun toArray(): FloatArray = a.copyOf(n)
    }

    fun objToGlb(text: String): ByteArray {
        val v = ArrayList<FloatArray>()
        val vn = ArrayList<FloatArray>()
        val vt = ArrayList<FloatArray>()
        val pos = FloatBuf(); val nor = FloatBuf(); val uv = FloatBuf()

        fun idx(s: String, size: Int): Int {
            if (s.isEmpty()) return -1
            val i = s.toInt()
            return if (i > 0) i - 1 else size + i
        }

        fun tri(a: Triple<Int, Int, Int>, b: Triple<Int, Int, Int>, c: Triple<Int, Int, Int>) {
            val ids = listOf(a, b, c)
            val pts = ids.map { v[it.first] }
            val hasN = ids.all { it.third >= 0 }
            var fn = floatArrayOf(0f, 1f, 0f)
            if (!hasN) {
                val u = floatArrayOf(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1], pts[1][2] - pts[0][2])
                val w = floatArrayOf(pts[2][0] - pts[0][0], pts[2][1] - pts[0][1], pts[2][2] - pts[0][2])
                val cx = u[1] * w[2] - u[2] * w[1]
                val cy = u[2] * w[0] - u[0] * w[2]
                val cz = u[0] * w[1] - u[1] * w[0]
                val len = sqrt(cx * cx + cy * cy + cz * cz).let { if (it == 0f) 1f else it }
                fn = floatArrayOf(cx / len, cy / len, cz / len)
            }
            for ((k, r) in ids.withIndex()) {
                val q = pts[k]
                pos.add(q[0]); pos.add(q[1]); pos.add(q[2])
                val nn = if (hasN) vn[r.third] else fn
                nor.add(nn[0]); nor.add(nn[1]); nor.add(nn[2])
                if (r.second >= 0) { uv.add(vt[r.second][0]); uv.add(1f - vt[r.second][1]) }
                else { uv.add(0f); uv.add(0f) }
            }
        }

        for (line in text.lineSequence()) {
            val t = line.trim()
            if (t.isEmpty() || t[0] == '#') continue
            val p = t.split(Regex("\\s+"))
            when (p[0]) {
                "v" -> if (p.size >= 4) v.add(floatArrayOf(p[1].toFloat(), p[2].toFloat(), p[3].toFloat()))
                "vn" -> if (p.size >= 4) vn.add(floatArrayOf(p[1].toFloat(), p[2].toFloat(), p[3].toFloat()))
                "vt" -> if (p.size >= 3) vt.add(floatArrayOf(p[1].toFloat(), p[2].toFloat()))
                "f" -> {
                    val refs = p.drop(1).map { tok ->
                        val parts = tok.split("/")
                        Triple(idx(parts[0], v.size), idx(parts.getOrElse(1) { "" }, vt.size), idx(parts.getOrElse(2) { "" }, vn.size))
                    }
                    for (i in 1 until refs.size - 1) tri(refs[0], refs[i], refs[i + 1])
                }
            }
        }
        require(pos.n > 0) { "No faces found in that .obj" }

        val n = pos.n / 3
        val posA = pos.toArray(); val norA = nor.toArray(); val uvA = uv.toArray()
        val mn = floatArrayOf(Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE)
        val mx = floatArrayOf(-Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE)
        for (i in 0 until n) for (k in 0..2) {
            val x = posA[i * 3 + k]
            if (x < mn[k]) mn[k] = x
            if (x > mx[k]) mx[k] = x
        }

        val bb = ByteBuffer.allocate(n * 12 + n * 12 + n * 8).order(ByteOrder.LITTLE_ENDIAN)
        posA.forEach { bb.putFloat(it) }
        norA.forEach { bb.putFloat(it) }
        uvA.forEach { bb.putFloat(it) }

        fun view(off: Int, len: Int) = JSONObject().put("buffer", 0).put("byteOffset", off).put("byteLength", len).put("target", 34962)
        fun acc(view: Int, type: String) = JSONObject().put("bufferView", view).put("componentType", 5126).put("count", n).put("type", type)

        val json = JSONObject()
            .put("asset", JSONObject().put("version", "2.0"))
            .put("scene", 0)
            .put("scenes", JSONArray().put(JSONObject().put("nodes", JSONArray().put(0))))
            .put("nodes", JSONArray().put(JSONObject().put("mesh", 0).put("name", "model")))
            .put("meshes", JSONArray().put(JSONObject().put("primitives", JSONArray().put(
                JSONObject()
                    .put("attributes", JSONObject().put("POSITION", 0).put("NORMAL", 1).put("TEXCOORD_0", 2))
                    .put("material", 0)))))
            .put("materials", JSONArray().put(JSONObject().put("doubleSided", true).put("pbrMetallicRoughness",
                JSONObject().put("baseColorFactor", JSONArray(listOf(0.85, 0.85, 0.85, 1.0)))
                    .put("metallicFactor", 0.0).put("roughnessFactor", 0.8))))
            .put("accessors", JSONArray()
                .put(acc(0, "VEC3")
                    .put("min", JSONArray(mn.map { it.toDouble() }))
                    .put("max", JSONArray(mx.map { it.toDouble() })))
                .put(acc(1, "VEC3"))
                .put(acc(2, "VEC2")))
            .put("bufferViews", JSONArray()
                .put(view(0, n * 12)).put(view(n * 12, n * 12)).put(view(n * 24, n * 8)))
            .put("buffers", JSONArray().put(JSONObject().put("byteLength", n * 32)))

        return writeGlb(json, bb.array())
    }
}
