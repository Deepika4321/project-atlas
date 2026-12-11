\# Level 2 Engineering Questionnaire



\## 1. Black Box Design

I chose a structured Markdown handover file at `candidate/black-box/handover.md` because it is easy for another engineer or AI assistant to read and understand. It separates verified facts, outdated claims, workcell changes, known faults, important source files, and recommended next actions. This makes the robot's current state and engineering history easy to continue without relying on previous chat context.



\## 2. Contradictions Caught

Two important contradictions were identified. First, the old claim that `baffle\_main` was 0.28m high and that a 0.36m clearance was sufficient became outdated after maintenance change MC-412 raised it to 0.42m. Second, the claim that the maximum speed limit was 0.80 was false: REC-02 confirmed that the accepted `speedScale` range is 0.05 to 1.0, and the simulator rejected 1.2. I also verified the IK seed behavior in `packages/kinematics/index.js` and the transient gripper slip using REC-06.



\## 3. Optimization Hypothesis \& Result

The Level 1 baseline showed an average execution time of 9.3531 seconds. I hypothesized that increasing the controller speed from 0.5 to 0.8 would reduce execution time without changing the collision-checked path or movement logic. After benchmarking all six scenarios twice, average time decreased to 6.7961 seconds, a 27.34% improvement. All 12 runs passed, with zero collisions; joint movement, path length, and command count remained unchanged.



\## 4. Trade-Offs \& Continuity

Increasing speed can reduce the time available for reacting to unexpected conditions, so collision checking, clearance rules, and gripper fault recovery must remain intact. I changed only the speed setting and retained the existing safety and recovery logic. The handover Markdown records verified facts, contradictions, maintenance changes, fault evidence, source files, and next actions, giving a fresh reader enough context to understand the robot's state and continue the work.



