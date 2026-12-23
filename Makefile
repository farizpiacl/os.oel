CXX=g++
CXXFLAGS=-std=c++17 -Wall -Wextra -pthread -O2
all: niit_os
niit_os: main.cpp
	$(CXX) $(CXXFLAGS) main.cpp -o niit_os
clean:
	rm -f niit_os *.log summary.txt
