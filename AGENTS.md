# Workspace instructions

## Build and test

- Always run build/test commands from the workspace root (`/workspaces/ros2_rolling_ws`).
- Source the workspace overlay first:
  ```bash
  source install.bash
  ```
- Build a single package:
  ```bash
  colcon build --packages-select <package_name>
  ```
- Run tests for a single package:
  ```bash
  colcon test --packages-select <package_name>
  ```
- After making any change to a package, always build it and run its tests:
  ```bash
  colcon build --packages-select <package_name>
  colcon test --packages-select <package_name>
  colcon test-result --verbose
  ```
  Do not consider a change done until the affected package's tests pass.

## Pre-commit

- Always run pre-commit, for every repository under `src/` whose files were modified in the
  session (e.g. `src/ros2_control`, `src/ros2_controllers`). Run it from that repository's root
  and fix anything it flags:
  ```bash
  cd /workspaces/ros2_rolling_ws/src/<repo>
  pre-commit run -a
  ```
- Apply the `LD_LIBRARY_PATH` fix below first: the `ament_cppcheck` hook shells out to
  `/usr/bin/cppcheck`, which fails with the same `GLIBCXX` errors without it.
- If hooks modify files, re-run the affected package's build/tests and pre-commit until clean.

## Environment fix: LD_LIBRARY_PATH

- In this dev container, `LD_LIBRARY_PATH` includes
  `/home/vscode/.vscode-server/extensions/mistralai.mistral-vibe-code-*/bin/_internal`,
  whose bundled `libstdc++.so.6` is older than what system tools need.
  This makes `cmake` (and anything linking `libjsoncpp`) fail with errors like
  `version 'GLIBCXX_3.4.32' not found (required by /usr/bin/cmake)`.
- Before any build/test command, strip the `vscode-server` entry from the path:
  ```bash
  export LD_LIBRARY_PATH=$(echo "$LD_LIBRARY_PATH" | tr ':' '\n' | grep -v 'vscode-server' | paste -sd:)
  ```
- Apply this after sourcing ROS (`source /opt/ros/rolling/setup.bash` or `source install.bash`)
  and in every new shell; `bash` tool calls do not persist environment changes.

## Pull requests in ros-controls

- After opening a PR in a `ros-controls` repository on GitHub, and after every push to one,
  always request a Copilot review:
  ```bash
  gh pr edit <number> -R ros-controls/<repo> --add-reviewer @copilot
  ```
