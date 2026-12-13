# Windows 一键部署脚本：安装/启动 Ollama -> 导入 wechat-schedule (Q8_0) -> 运行验收测试
$ErrorActionPreference = "Stop"
$KitRoot = Split-Path -Parent $PSScriptRoot
$ModelDir = Join-Path $KitRoot "model"
$VerifyScript = Join-Path $PSScriptRoot "verify_deploy.py"

function Find-Ollama {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe",
        "C:\Program Files\Ollama\ollama.exe"
    )
    foreach ($p in $candidates) {
        if (Test-Path $p) { return $p }
    }
    return $null
}

Write-Host "=== [1/4] 检查 Ollama 安装状态 ===" -ForegroundColor Cyan
$OllamaExe = Find-Ollama
if (-not $OllamaExe) {
    Write-Host "未检测到 Ollama，尝试通过 winget 自动安装..." -ForegroundColor Yellow
    winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements
    Start-Sleep -Seconds 3
    $OllamaExe = Find-Ollama
    if (-not $OllamaExe) {
        throw "自动安装 Ollama 后仍未找到 ollama.exe，请手动前往 https://ollama.com 安装后重新运行本脚本。"
    }
}
Write-Host "已找到 Ollama: $OllamaExe" -ForegroundColor Green

Write-Host "=== [2/4] 检查并启动 Ollama 本地服务 (127.0.0.1:11434) ===" -ForegroundColor Cyan
$alive = $false
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3 | Out-Null
    $alive = $true
} catch {}

if (-not $alive) {
    Write-Host "正在后台启动 ollama serve ..." -ForegroundColor Yellow
    Start-Process -FilePath $OllamaExe -ArgumentList "serve" -WindowStyle Hidden
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null
            $alive = $true
            break
        } catch {}
    }
}
if (-not $alive) { throw "无法连接到 http://127.0.0.1:11434，请手动启动 Ollama 桌面程序后重试。" }
Write-Host "Ollama 服务运行正常！" -ForegroundColor Green

Write-Host "=== [3/4] 检查模型权重并导入 wechat-schedule (Q8_0) ===" -ForegroundColor Cyan
$GgufPath = Join-Path $ModelDir "qwen3.5-4b-wechat-schedule-Q8_0.gguf"
if (-not (Test-Path $GgufPath)) {
    Write-Host "本地未找到 GGUF 权重，正在从 GitHub Releases 自动下载并合并..." -ForegroundColor Yellow
    $env:PYTHONUTF8 = "1"
    python (Join-Path $PSScriptRoot "download_model.py")
    if ($LASTEXITCODE -ne 0) { throw "自动下载 GGUF 权重失败，请检查网络或手动从 Releases 下载。" }
}
Push-Location $ModelDir
try {
    & $OllamaExe create wechat-schedule -f Modelfile
    if ($LASTEXITCODE -ne 0) { throw "ollama create wechat-schedule 失败" }
} finally {
    Pop-Location
}
Write-Host "模型 wechat-schedule 注册完成！" -ForegroundColor Green

Write-Host "=== [4/4] 运行端到端验收测试 ===" -ForegroundColor Cyan
$env:PYTHONUTF8 = "1"
python $VerifyScript
if ($LASTEXITCODE -ne 0) { throw "验收测试未通过，请查看上方输出。" }

Write-Host "`n部署全部完成！OpenAI 兼容 API: http://127.0.0.1:11434/v1  模型名: wechat-schedule" -ForegroundColor Green
