param([int]$Port, [string]$Model = "gemini-3.5-flash-lite")
if (-not $env:GEMINI_API_KEY) {
    $secure = Read-Host "Paste your Gemini API key, then press Enter" -AsSecureString
    $k = ([System.Net.NetworkCredential]::new("", $secure).Password).Trim()
    if ($k.Length -gt 0 -and ($k.Length % 2 -eq 0) -and ($k.Substring(0, $k.Length / 2) -eq $k.Substring($k.Length / 2))) { $k = $k.Substring(0, $k.Length / 2); "Duplicate removed" }
    $env:GEMINI_API_KEY = $k
}
$env:GEMINI_MODEL = $Model
"Key length: " + $env:GEMINI_API_KEY.Length
$cfg = (Select-String -Path examples\*\agent.yaml -Pattern "port:\s*$Port\b" | Select-Object -First 1).Path
if (-not $cfg) { "No agent config uses port $Port"; return }
if ($env:GEMINI_API_KEY.Length -eq 0) { "No key set - not starting"; return }
"Starting $cfg on port $Port with model $Model"
python -m a2a_kit.cli serve --config $cfg
