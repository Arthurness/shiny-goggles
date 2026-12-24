#!/bin/bash
export NVIDIA_API_KEY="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"
export OPENAI_API_KEY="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"
export OPENAI_BASE_URL="https://integrate.api.nvidia.com/v1"
export OPENCODE_API_KEY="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"
export OPENCODE_CONFIG="/data/data/ai.antigem/files/home/.antigem_bridge/opencode/opencode.json"
exec /data/data/ai.antigem/files/home/.opencode/bin/opencode serve --hostname 127.0.0.1 --port 35175
