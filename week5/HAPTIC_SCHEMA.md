# Haptic interface and measurement contract

The fixed hole frame has its origin at the hole opening, with axes parallel to robot base/world. The peg TCP origin is at its tip, with +Z toward the wrist. Translational positions and velocities use metres and m/s, rotations use wxyz quaternions and rad/s. The archive records values each 1/120 s. Camera and control are each 20 Hz. The first contact event in the new study requires contact points and a detailed normal load sum above 0.05 N; the historical inspection panel uses aggregate normal magnitude above 0.05 N. Distinguish these onset definitions when comparing historical plots.

## Raw and reconstructed channels

| Field | Frame and unit |
| --- | --- |
| `time_s`, `time_since_first_contact_s` | simulation time in s |
| `tcp_position_hole_m`, `tcp_orientation_hole_wxyz` | measured relative pose |
| `tcp_linear_velocity_hole_m_s`, `tcp_angular_velocity_hole_rad_s` | finite-difference measured velocity in hole frame |
| `hole_normal_force_world_n` | filtered peg/hole normal vector, N |
| `hole_tangential_force_world_n` | summed friction anchor vectors, N |
| `resultant_contact_force_world_n` | same-step vector sum, N |
| `hole_normal_contact_points_world_m`, `hole_friction_points_world_m` | individual points; raw vectors retained |
| `external_force_world_n` | Newton–Euler reconstruction, N |
| `external_torque_tip_tcp_nm` | Newton–Euler moment shifted to peg tip and rotated to TCP axes, N·m |
| `external_force_resultant_residual_n` | magnitude of difference between reconstructed and contact-channel resultant |
| `point_normal_aggregate_residual_n` | detailed normal-force vector sum minus aggregate |
| `point_contact_torque_peg_nm_diagnostic` | incomplete point-based moment estimate, N·m, diagnostic |

The reconstructed moment uses the child fixed-joint wrench, gravity, mass, COM acceleration, angular acceleration and world inertia. Known moving loads at the wrist reference passed 10 predeclared cases. Three rigid contact/clear pilot configurations cross-checked the reconstructed force against the aggregate normal/friction sensor channels. The same method was subsequently applied to all 42 dynamic matrix runs, with a maximum force reconstruction residual of 0.000741 N across all 86,400 time samples and 16,779 contact samples. Independent contact moment ground truth and physical sensor calibration remain separate checks.

## Normal and two tangent values

With one planar contact, define a unit normal n and orthonormal tangent basis (tx, ty). A positive load Fn and signed Ft components give mu = sqrt(Ftx^2+Fty^2)/Fn when Fn is nonzero. During sliding, this ratio can estimate dynamic friction. During sticking, it is the mobilized friction ratio. The team's planar controlled moving references at both 120 and 240 Hz confirmed the assigned dynamic coefficient 0.25, for both +X and -Y sliding directions.

The peg–hole scene can have multiple simultaneously active local normals. In that case the net normal and net friction vectors need not be perpendicular. The detailed normal point sum has an observed undercount. To provide well-defined aggregate features while protecting fidelity, the dynamic matrix preserves:

- `Fn_aggregate_n` = norm of aggregate normal;
- `Ftx_projected_n`, `Fty_projected_n` in a reproducible tangent basis orthogonal to aggregate normal;
- `Ft_parallel_residual_n` = the part of the aggregate friction parallel to the selected normal, which the two tangent components cannot encode;
- `mu_projected_diagnostic` = sqrt(Ftx_projected_n^2+Fty_projected_n^2)/Fn_aggregate_n;
- `net_force_ratio_diagnostic` = norm of aggregate friction / norm of aggregate normal;
- all original full 3-D vectors and the basis vectors. Both ratios are null where Fn is below 0.05 N. These two aggregate ratios are diagnostic in multi-contact runs.

### Actual +20° example

Run 2319634 at physics t = 17.258333 s. Tip relative position is (0.104, 1.001, -4.122) mm, with signed depth 4.122 mm. Normal magnitude 6.2622 N, friction magnitude 6.1928 N, resultant 0.6252 N. The independently reconstructed force differs from the sensor resultant by 0.00000946 N.

In the aggregate-normal tangent basis, Ftx=0.0325 N and Fty=0.6163 N, resulting in projected diagnostic ratio 0.0986. The omitted parallel component is -6.1620 N. The net ratio is 0.9889. The different ratios show why the multi-contact result cannot be collapsed into three physically orthogonal force channels without preserving the contact geometry.

The tip moment estimate in TCP coordinates at this same sample is (-0.047758, -0.001194, -0.012876) N·m. The maximum norm over the run is 0.088930 N·m at t = 17.208333 s, a different timestamp. This sample-to-sample relationship is retained in the time series.

## Proposed interfaces for later model comparison

The current visual model uses image, text and 8-D proprioception and predicts eight 7-D Cartesian actions. For a future haptic variant, the direct physical-observable channel candidate is a 6-D external wrench (3 force components and 3 torque components) in the fixed tool reference frame, optionally with a short timestamped causal history. The simulator contact-specific normal/tangent decomposition and friction ratios can be stored as research and evaluation labels. Their availability on the real robot must be agreed with the hardware team.

At each control boundary, the policy can use only haptic measurements at or before that observation timestamp. Preserve all six physics samples in the preceding control interval, their validity and the current pose; do not include future contact, evaluator hole ground truth or expert target pose in the model inputs. Fit haptic normalization exclusively on the frozen training split. Use the same seen/unseen held-out configuration sets to compare visual-only and haptic-conditioned policies after the corresponding training and measurement interfaces are verified.
