## Create the block
`ros2 launch moving_aruco moving_aruco.launch.py world_name:=square`

## Teleop
`ros2 run teleop_twist_keyboard teleop_twist_keyboard   --ros-args --remap cmd_vel:=/aruco_cmd_vel`
