# Guarda tu API key de Claude en .env sin mostrarla en pantalla.
# Uso:  & .\set-key.ps1

$secure = Read-Host -Prompt 'Pega tu API key de Anthropic (no se mostrara) y pulsa Enter' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim()
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
}

if (-not $key) {
    Write-Host 'No has pegado nada. No se ha cambiado .env' -ForegroundColor Yellow
    return
}
if (-not $key.StartsWith('sk-ant-')) {
    Write-Host 'Aviso: la clave no empieza por sk-ant-. Revisa que sea correcta.' -ForegroundColor Yellow
}

$envPath = Join-Path $PSScriptRoot '.env'
$content = "# API key de Claude (no subir a git)`nANTHROPIC_API_KEY=$key`n"
[IO.File]::WriteAllText($envPath, $content, (New-Object Text.UTF8Encoding $false))
$key = $null

Write-Host 'Listo: clave guardada en .env' -ForegroundColor Green
Write-Host 'Vuelve al chat y dime que ya esta para reiniciar el servidor.'
