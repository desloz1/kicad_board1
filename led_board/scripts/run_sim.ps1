# Re-export the SPICE netlist from KiCad and run all ngspice decks.
# Usage:  powershell -File scripts\run_sim.ps1
$root = Split-Path -Parent $PSScriptRoot
$kicad = 'H:\KICAD\bin\kicad-cli.exe'
$ngspice = 'H:\Spice64\bin\ngspice_con.exe'
$python = 'H:\KICAD\bin\python.exe'

& $kicad sch export netlist --format spice (Join-Path $root 'led_board.kicad_sch') -o (Join-Path $root 'led_board.cir')
Push-Location (Join-Path $root 'sim')
try {
    $ErrorActionPreference = 'Continue'   # ngspice prints notes on stderr
    foreach ($deck in 'led_op', 'led_sweep', 'led_reverse') {
        & $ngspice -b "$deck.cir" > "$deck.log" 2>&1
        Write-Host "ran $deck.cir"
    }
    & $python 'plot_iv.py'
} finally {
    Pop-Location
}
