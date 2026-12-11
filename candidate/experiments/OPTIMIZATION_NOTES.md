
# Level 2 Optimization Report

## Hypothesis
Increasing SPEED from 0.5 to 0.8 will reduce simulation time while maintaining reliability.

## Change
File: candidate/controller/mission_controller.py

Changed SPEED = 0.5 to SPEED = 0.8.

## Before vs After

| Metric | Baseline | Optimized |
|---|---:|---:|
| Average simTime | 9.3531s | 6.7961s |
| Joint movement | 10.8829 rad | 10.8829 rad |
| TCP path | 2.2571m | 2.2570m |
| Commands | 9.83 | 9.83 |
| Successful runs | 12/12 | 12/12 |
| Collisions | 0 | 0 |

## Improvement
Average simulation time improved by 27.34%, approximately 2.557 seconds.

## Trade-off
SPEED=0.8 is within the allowed maximum of 1.0. Higher speed may reduce execution margin, so reliability must continue to be tested.

## Conclusion
Retain SPEED=0.8 based on measured improvement and successful benchmark results.

