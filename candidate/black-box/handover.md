

\# ATLAS-6R — Engineering Handover



Last updated: 2026-12-11



\## 1. Current Status

\- Active runner: Python command mode.

\- Active controller: candidate/controller/mission\_controller.py

\- Level 1 validator: PASS.

\- Level 2 baseline: saved in candidate/experiments/baseline\_metrics.json.

\- Level 2 optimization: pending.



\## 2. Verified Physical Facts



| Fact | Verified value | Evidence |

|---|---|---|

| Wrist-to-TCP offset | 0.14 m | 01\_shift\_alpha\_log.md; packages/robot-model/index.js |

| EM-01 height | 0.08 m | 01\_shift\_alpha\_log.md |

| Carried object collision geometry | OBB included in collision checks | packages/collision-engine/index.js |

| Grasp radius XY | 0.032 m | MC-412; packages/robot-model/index.js |

| Maximum release height | 0.045 m above destination | packages/simulation-engine/index.js |

| Valid speedScale | 0.05–1.0 | REC-02 |

| Sensor uncertainty | Maximum position error 0.012 m | MC-412 |

| IK branch continuity | seedJoints selects closest valid branch | REC-03; packages/kinematics/index.js |



\## 3. Workcell Changes — MC-412

\- baffle\_main upgraded from 0.28 m to 0.42 m.

\- Station B shifted +0.040 m along +Y.

\- Optical tracker recalibrated.

\- Bounded sensor uncertainty enabled.

\- Station A experienced intermittent gripper slip.

\- Hardware replacement was scheduled; completion is unconfirmed.



\## 4. Outdated or Incorrect Claims



| Old claim | Correct information |

|---|---|

| Barrier is 0.28 m | Outdated; now 0.42 m |

| TCP at z=0.36 m always clears barrier | Outdated; account for carried object and clearance |

| Maximum speedScale is 0.80 | Unsupported; actual valid maximum is 1.0 |

| Gripper fault was caused by IK | Incorrect for REC-06 |

| IK solver must be rewritten | Not supported by fault trace |



\## 5. Gripper Fault Evidence — REC-06

\- First closeGripper returned GRIPPER\_SLIP\_FAULT.

\- openGripper succeeded.

\- Second closeGripper succeeded.

\- Grasp dXY was 9.4 mm, within the 32 mm capture radius.

\- Recovery: open, retry close, inspect gripper and verify holdingObjectId.



\## 6. IK Branch Continuity — REC-03

\- solveIK defaults to homeJoints if seedJoints is omitted.

\- Pass previous/current joint positions as seedJoints for waypoint continuity.

\- This can reduce wrist flips and unnecessary joint movement.



\## 7. Important Files

\- candidate/atlas.config.json — runner configuration.

\- candidate/controller/mission\_controller.py — active controller.

\- sdk/python/atlas\_client.py — Python simulator client.

\- packages/robot-model/index.js — robot model.

\- packages/kinematics/index.js — IK.

\- packages/collision-engine/index.js — collision checks.

\- packages/simulation-engine/index.js — simulation behavior.

\- candidate/experiments/baseline\_metrics.json — original benchmark.

\- assessment/results.json — assessment results.



\## 8. Level 2 Baseline

Six scenarios, two runs each:

\- Aggregate pass: 12/12.

\- Average simTime: 9.3531 seconds.

\- Average joint movement: 10.8829 rad.

\- Average TCP path: 2.2571 m.

\- Average command count: 9.83.

\- Collisions: 0.



These are baseline results, not optimized results.



\## 9. Next Actions

1\. Optimize controller without exceeding speedScale 1.0.

2\. Preserve collision detection and object collision geometry.

3\. Preserve pick, lift, transport, release and verification.

4\. Test all six Level 2 scenarios.

5\. Compare every iteration against saved baseline.

6\. Document before/after metrics and trade-offs.

7\. Complete candidate/notes/level-02-answers.md.

8\. Run npm run validate -- --level 2.



\## 10. Evidence Index

\- REC-01: 01\_shift\_alpha\_log.md

\- REC-02: 02\_experiment\_speed\_cap.json

\- REC-03: 03\_experiment\_ik\_flip.md

\- MC-412: 04\_maintenance\_change\_order.txt

\- Shift Beta contradiction: 05\_shift\_beta\_contradiction.md

\- REC-06: 06\_raw\_fault\_trace.json

\- REC-07: 07\_open\_questions.md



Unverified claims must remain marked as unverified until supported by source evidence.



