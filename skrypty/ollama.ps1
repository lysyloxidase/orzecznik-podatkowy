$ErrorActionPreference = 'Stop'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_HOST = '127.0.0.1:11435'
$env:OLLAMA_DEBUG_LOG_REQUESTS = 'false'
ollama serve
exit $LASTEXITCODE
