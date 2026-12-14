# Empeche la mise en veille de Windows tant que ce processus tourne (aucun reglage systeme modifie).
# Usage : powershell -File scripts/keep_awake.ps1 <fichier_stop>   (s'arrete quand le fichier existe)
param([string]$StopFile)
$sig = '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
$api = Add-Type -MemberDefinition $sig -Name 'Veille' -Namespace 'Lab12' -PassThru
# ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
$null = $api::SetThreadExecutionState([uint32]2147483651)
while (-not (Test-Path $StopFile)) { Start-Sleep -Seconds 20 }
$null = $api::SetThreadExecutionState([uint32]2147483648)
