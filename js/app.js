/* ======================================================================
   ARTHURCORP — Site Behaviour
   ====================================================================== */

// ── Reveal-on-scroll ──────────────────────────────────────────────
const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("active");
      }
    });
  },
  { threshold: 0.12 }
);

document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));

// Mark reveal targets
document.querySelectorAll(".about-card, .agent-card, .service-card, .process-steps li, .contact-form, .contact-info").forEach((el) => {
  el.classList.add("reveal");
});

// ── Navbar scroll effect & mobile toggle ──────────────────────────
const navbar = document.getElementById("navbar");
const navLinks = document.getElementById("nav-links");
const navToggle = document.getElementById("nav-toggle");

window.addEventListener("scroll", () => {
  if (window.scrollY > 20) {
    navbar.style.boxShadow = "0 4px 24px rgba(0,0,0,0.35)";
  } else {
    navbar.style.boxShadow = "none";
  }
});

navToggle.addEventListener("click", () => {
  const open = navLinks.classList.toggle("open");
  navToggle.setAttribute("aria-expanded", open);
});

// Close mobile menu on link click
document.querySelectorAll(".nav-links a").forEach((a) => {
  a.addEventListener("click", () => {
    navLinks.classList.remove("open");
    navToggle.setAttribute("aria-expanded", "false");
  });
});

// ── Contact form ──────────────────────────────────────────────────
const form = document.getElementById("contact-form");
const submitBtn = document.getElementById("submit-btn");
const btnText = document.getElementById("btn-text");
const btnLoading = document.getElementById("btn-loading");
const formMessage = document.getElementById("form-message");

// Formspree endpoint — replace with your own Formspree form action URL.
// Get one free at https://formspree.io (no backend required, works on GitHub Pages).
const FORMSPREE_ACTION = ""; // e.g. "https://formspree.io/f/your-form-id"

function saveLocally(data) {
  try {
    const existing = JSON.parse(localStorage.getItem("arthurcorp_messages") || "[]");
    existing.push({ ...data, receivedAt: new Date().toISOString() });
    localStorage.setItem("arthurcorp_messages", JSON.stringify(existing));
  } catch (e) {
    console.warn("localStorage save failed:", e);
  }
}

function showMessage(text, kind) {
  formMessage.textContent = text;
  formMessage.className = `form-message ${kind}`;
  formMessage.style.display = "block";
  setTimeout(() => { formMessage.style.display = "none"; }, 7000);
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const data = {
    name: form.name.value.trim(),
    email: form.email.value.trim(),
    project: form.project.value.trim(),
    priority: form.priority.value,
  };

  // UI loading state
  submitBtn.disabled = true;
  btnText.style.display = "none";
  btnLoading.style.display = "inline";
  showMessage("", "");

  let sent = false;

  // 1. Try Formspree (real submission — persists on Formspree)
  if (FORMSPREE_ACTION) {
    try {
      const res = await fetch(FORMSPREE_ACTION, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(data),
      });
      if (res.ok) {
        sent = true;
        showMessage("Message sent to Hermes. Arthur will review it shortly.", "success");
        form.reset();
      }
    } catch (err) {
      console.warn("Formspree send failed:", err);
    }
  }

  // 2. localStorage fallback (works immediately without any backend)
  saveLocally(data);
  if (!sent) {
    showMessage("Saved locally (configure Formspree in js/app.js to forward to Hermes).", "error");
  }

  submitBtn.disabled = false;
  btnText.style.display = "inline";
  btnLoading.style.display = "none";
});
