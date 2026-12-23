NIIT-OS Simulator (C++17)
=========================
Files:
  main.cpp       Integrated C++ source
  jobs.txt       Common workload input (editable; whitespace-separated)
  Makefile       Build instructions
  run_all.sh     Automated module runs and log collection

Build on Ubuntu/Linux:
  make
  ./niit_os jobs.txt

Run the automation:
  chmod +x run_all.sh
  ./run_all.sh

Menu:
  1 scheduling/process creation
  2 POSIX threads and synchronization
  3 deadlock
  4 memory and disk
  5 all modules

Important implementation notes:
- The scheduling module forks and reaps one child per job.
- RR quantum is 3.
- Tie-breaking uses the smaller PID where applicable.
- The memory module keeps the remaining space in each partition as a smaller hole, allowing later allocations from that remainder.
- Input workload rows are read from jobs.txt; change rows to test another workload.
- The deadlock matrices are initialized from the supplied Tables 2 and 3.
- Compile with g++ -std=c++17 -Wall -Wextra -pthread.

GUI (Linux, or WSL on Windows):
  sudo apt install g++ make python3-pyqt5     (once)
  sh run_gui.sh
  The GUI (gui.py) runs ./niit_os and draws its output; all results come from main.cpp.
  logo.png is the institute logo shown in the header; the colours are taken from it.

Fix in main.cpp:
  Menu option 2 used to hang: consumers started only after the producers were
  joined, so producers blocked on the full 3-slot buffer. Consumers now start
  first and exit when they receive an empty (sentinel) job.
