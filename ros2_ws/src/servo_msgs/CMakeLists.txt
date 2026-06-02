cmake_minimum_required(VERSION 3.8)
project(servo_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/ServoCommand.msg"
  "msg/ServoState.msg"
  "srv/SetPosition.srv"
  "srv/SetTorque.srv"
  "srv/Ping.srv"
  "srv/EmergencyStop.srv"
  "srv/SyncWrite.srv"
  "srv/GetServoInfo.srv"
  DEPENDENCIES std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
