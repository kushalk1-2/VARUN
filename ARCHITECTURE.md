# VARUN architecture

main.py (text menu) -> brain/coordinator.py (Coordinator) -> agents
                   -> monitor/system_monitor.py (CPU, RAM, storage via psutil)

Each agent has a `name` and a `run(task)` method that returns text.
A real AI connection can replace PlaceholderAgent if it offers the same two things.
The system monitor reads live CPU, RAM, and storage stats using `psutil` (`requirements.txt`).
