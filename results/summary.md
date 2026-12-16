## Instruction mix (2 minutes of play)

| Game | Instructions | Arith/logic | Data transfer | Control |
|---|---:|---:|---:|---:|
| Br8kout | 54,931 | 5,749 (10.5%) | 19,274 (35.1%) | 29,908 (54.4%) |
| Flight Runner | 50,079 | 4,529 (9.0%) | 20,396 (40.7%) | 25,154 (50.2%) |
| Cave Explorer | 22,211 | 5,709 (25.7%) | 6,448 (29.0%) | 10,054 (45.3%) |

## Top 5 opcodes per game

- **Br8kout**: 4XNN 15.9%, 2NNN 12.9%, 00EE 12.9%, 6XNN 9.8%, DXYN 8.8%
- **Flight Runner**: 6XNN 16.0%, 4XNN 11.4%, 3XNN 8.4%, DXYN 8.1%, 1NNN 6.8%
- **Cave Explorer**: 3XNN 14.1%, 1NNN 11.1%, 8XYE 9.6%, 4XNN 8.5%, 7XNN 7.1%

## CPI and CPU time (1 MHz clock, DXYN = 1 + 3 x N)

| Game | IC | Cycles | CPI | CPU time | Pipelined cycles | Pipelined CPI | Pipelined CPU time | Speed-up |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Br8kout | 54,931 | 113,394 | 2.064 | 113.4 ms | 109,463 | 1.993 | 109.5 ms | 1.04x |
| Flight Runner | 50,079 | 98,726 | 1.971 | 98.7 ms | 91,009 | 1.817 | 91.0 ms | 1.08x |
| Cave Explorer | 22,211 | 44,290 | 1.994 | 44.3 ms | 36,795 | 1.657 | 36.8 ms | 1.20x |

## Pipeline details

| Game | Taken jumps/skips/calls/returns | % of IC | Load-use stalls (FX65) | Stalls if every LD counts | Pipelined CPI with every LD |
|---|---:|---:|---:|---:|---:|
| Br8kout | 27,264 | 49.6% | 0 | 7,968 | 2.138 |
| Flight Runner | 20,463 | 40.9% | 0 | 8,022 | 1.977 |
| Cave Explorer | 7,038 | 31.7% | 504 | 2,212 | 1.734 |

## Cache: best AMAT per game (hit 1 cycle, miss penalty 25 cycles)

| Game | Size | Best config | Miss rate | AMAT |
|---|---:|---|---:|---:|
| Br8kout | 16 B | 16 B blocks, 1-way | 22.91% | 6.73 |
| Br8kout | 64 B | 16 B blocks, 4-way | 10.46% | 3.61 |
| Br8kout | 128 B | 4 B blocks, 4-way | 3.50% | 1.87 |
| Br8kout | 256 B | 16 B blocks, 1-way | 0.01% | 1.00 |
| Br8kout | 512 B | 16 B blocks, 1-way | 0.01% | 1.00 |
| Flight Runner | 16 B | 8 B blocks, 2-way | 22.37% | 6.59 |
| Flight Runner | 64 B | 16 B blocks, 4-way | 10.92% | 3.73 |
| Flight Runner | 128 B | 16 B blocks, 2-way | 6.19% | 2.55 |
| Flight Runner | 256 B | 4 B blocks, 4-way | 0.11% | 1.03 |
| Flight Runner | 512 B | 16 B blocks, 1-way | 0.02% | 1.00 |
| Cave Explorer | 16 B | 16 B blocks, 1-way | 19.30% | 5.83 |
| Cave Explorer | 64 B | 16 B blocks, 4-way | 8.45% | 3.11 |
| Cave Explorer | 128 B | 16 B blocks, 2-way | 6.52% | 2.63 |
| Cave Explorer | 256 B | 4 B blocks, 4-way | 0.88% | 1.22 |
| Cave Explorer | 512 B | 16 B blocks, 4-way | 0.18% | 1.05 |

## Direct-mapped miss rate (%), rows = cache size, columns = block size

**Br8kout**

| Size | 2 B | 4 B | 8 B | 16 B |
|---:|---:|---:|---:|---:|
| 16 | 63.82 | 42.08 | 30.29 | 22.91 |
| 32 | 56.68 | 36.27 | 24.15 | 17.19 |
| 64 | 30.25 | 19.88 | 13.69 | 10.64 |
| 128 | 9.48 | 8.94 | 6.85 | 6.25 |
| 256 | 0.09 | 0.04 | 0.02 | 0.01 |
| 512 | 0.09 | 0.04 | 0.02 | 0.01 |

**Flight Runner**

| Size | 2 B | 4 B | 8 B | 16 B |
|---:|---:|---:|---:|---:|
| 16 | 57.58 | 36.67 | 24.94 | 26.09 |
| 32 | 56.09 | 31.45 | 18.20 | 16.31 |
| 64 | 49.76 | 28.22 | 17.03 | 13.89 |
| 128 | 25.67 | 14.37 | 8.53 | 8.40 |
| 256 | 0.30 | 0.92 | 1.57 | 1.55 |
| 512 | 0.13 | 0.06 | 0.03 | 0.02 |

**Cave Explorer**

| Size | 2 B | 4 B | 8 B | 16 B |
|---:|---:|---:|---:|---:|
| 16 | 44.56 | 29.88 | 20.60 | 19.30 |
| 32 | 35.25 | 22.19 | 15.69 | 15.55 |
| 64 | 29.15 | 18.18 | 12.47 | 11.06 |
| 128 | 21.71 | 13.39 | 9.17 | 8.66 |
| 256 | 13.00 | 7.87 | 6.15 | 5.40 |
| 512 | 12.52 | 7.38 | 5.04 | 4.39 |

