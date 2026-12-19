# LED Indicator 5V — KiCad 10 + ngspice

Placa para acender um LED a partir de uma alimentação de 5 V, com proteção contra
polaridade invertida. O esquemático é simulado com o ngspice (o mesmo netlist que o
simulador embutido do KiCad usa) e o layout foi verificado com DRC sem violações.

![PCB 3D](docs/pcb_top.png)

## Circuito

```
J1.1 (+5V) ──▶|── D2 (1N4148) ──[ R1 220R ]──▶|── D1 (LED vermelho 5 mm) ── J1.2 (GND)
                 proteção                     limita           indica
```

| Ref | Valor | Footprint | Função |
|-----|-------|-----------|--------|
| J1  | 5V_IN | `Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical` | entrada 5 V / GND |
| D2  | 1N4148 | `Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal` | proteção de polaridade |
| R1  | 220R | `Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal` | limita a corrente |
| D1  | LED_RED_5mm | `LED_THT:LED_D5.0mm` | indicador |
| V1  | 5V | — (excluída da placa) | fonte só para simulação |

Equação de projeto:

```
I = (VIN - Vf(D2) - Vf(D1)) / R1
  = (5.0 - 0.70 - 1.98) / 220  =  10.55 mA
```

Com 5.5 V (tolerância de USB): 12.7 mA — bem abaixo dos 20 mA típicos do LED.
Dissipação em R1: I²·R = 24.5 mW (resistor de 1/4 W sobra).
Polaridade invertida: D2 bloqueia, corrente de fuga ≈ 5 pA.

## Simulação (ngspice)

O netlist é exportado direto do KiCad e os modelos vêm dos campos `Sim.Device` /
`Sim.Params` do esquemático:

| Arquivo | Análise |
|---------|---------|
| `led_board.cir` | netlist SPICE exportado pelo KiCad (`kicad-cli sch export netlist --format spice`) |
| `sim/led_op.cir` | ponto de operação em 5 V |
| `sim/led_sweep.cir` | varredura DC 0…5,5 V (gera `led_sweep.dat`) |
| `sim/led_reverse.cir` | polaridade invertida −5…0 V |

Resultado do ponto de operação (`sim/led_op.log`):

```
v(/vin)   = 5.000000e+00
i(v1)     = -1.05516e-02   (fonte entrega 10,55 mA)
@d1[id]   = 1.055164e-02   (corrente no LED)
v(/d2k)   = 4.303060e+00   -> Vf(D2) = 0.697 V
v(/d1a)   = 1.981712e+00   -> Vf(D1) = 1.982 V
```

Curva corrente × tensão: [`docs/led_iv.svg`](docs/led_iv.svg)

| VIN | I(LED) |
|-----|--------|
| 3.3 V | 3.46 mA |
| 4.5 V | 8.42 mA |
| 5.0 V | 10.55 mA |
| 5.5 V | 12.70 mA |

Modelos usados (ajustáveis em `scripts/gen_sch.py`):

* LED vermelho: `is=1e-20 n=1.8 rs=4.7 cjo=10p` (Vf ≈ 2.0 V a 10 mA)
* 1N4148: `is=2.52e-9 n=1.752 rs=0.568 cjo=4p`

## Placa

* 48 × 28 mm, 2 camadas, componentes THT (fácil de montar/etchar em casa).
* Trilhas de 0,6 mm em F.Cu, retorno de GND por baixo dos componentes.
* 4 furos de montagem M2.5 (NPTH).
* Serigrafia: “5V LED”, “+5V”, “GND”.
* DRC: 0 violações, 0 pads não conectados. ERC: 0 violações.

Arquivos de fabricação em `fab/` (Gerbers + Excellon, origin absoluta).

## Como reproduzir

```powershell
# 1. Esquemático (símbolos padrão do KiCad embutidos + campos de simulação)
H:\KICAD\bin\python.exe scripts\gen_sch.py

# 2. PCB (footprints padrão, trilhas, borda, serigrafia)
H:\KICAD\bin\python.exe scripts\gen_pcb.py

# 3. Verificações
H:\KICAD\bin\kicad-cli.exe sch erc  led_board.kicad_sch -o erc.rpt
H:\KICAD\bin\kicad-cli.exe pcb drc  led_board.kicad_pcb -o drc.rpt
H:\KICAD\bin\kicad-cli.exe pcb render -o docs\pcb_top.png --quality high --floor led_board.kicad_pcb

# 4. Simulação (exporta netlist + roda ngspice + gera o gráfico)
powershell -File scripts\run_sim.ps1

# 5. Fabricação
H:\KICAD\bin\kicad-cli.exe pcb export gerbers --no-x2 --layers F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts -o fab\ led_board.kicad_pcb
H:\KICAD\bin\kicad-cli.exe pcb export drill --format excellon --drill-origin absolute -o fab\ led_board.kicad_pcb
```

Os dois scripts de geração só precisam ser rodados se você quiser alterar o projeto;
os arquivos `.kicad_sch` / `.kicad_pcb` já estão prontos para abrir no KiCad.

## Estrutura

```
led_board/
├── led_board.kicad_pro / .kicad_sch / .kicad_pcb
├── led_board.cir              netlist SPICE exportado pelo KiCad
├── erc.rpt / drc.rpt          relatórios (0 violações)
├── scripts/
│   ├── gen_sch.py             gera o esquemático (símbolos padrão do KiCad)
│   ├── gen_pcb.py             gera o PCB via pcbnew
│   ├── run_sim.ps1            exporta netlist + roda os decks ngspice
│   └── check_sexpr.py         conferência rápida de parênteses/S-expr
├── sim/                       decks, logs, dados e plot
├── docs/                      render 3D, SVG do esquemático, gráfico I×V
└── fab/                       Gerbers + drill
```

## Próximos passos possíveis

* Trocar R1 por 150R para LEDs azuis/brancos (Vf ≈ 3,2 V) — recalcular com o sweep.
* Adicionar um capacitor de 100 nF na entrada, caso a alimentação seja ruidosa.
* Versão SMD (0805) para fabricação em série.
