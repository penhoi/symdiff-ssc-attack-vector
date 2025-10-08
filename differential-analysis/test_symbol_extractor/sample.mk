# This Makefile was auto-generated for parallel execution.
# To build all configurations, run: make -j <number_of_cores>

SHELL := /bin/bash
SOURCE_DIR := "/home/yph/Active_Projects/symdiff/source/onlymain"

.PHONY: all clean


.PHONY: config_1
# compiler='g++' / optimization_level='-O0' / build_method='separated' / link_mode='executable' / position_independence='default' / lto_mode='default' / visibility='default' / sanitizer='default' / misc_options='default' / binary_path='build/config_1/main'
config_1:
	@echo '--- Building Config 1: g++ / -O0 / executable ---'
	@mkdir -p build/config_1
	g++ $(SOURCE_DIR)/main.cpp -c -o build/config_1/main.o -O0
	g++ build/config_1/main.o -o build/config_1/main -O0

.PHONY: config_2
# compiler='g++' / optimization_level='-O0' / build_method='separated' / link_mode='executable' / position_independence='default' / lto_mode='default' / visibility='default' / sanitizer='default' / misc_options='-fno-common' / binary_path='build/config_2/main'
config_2:
	@echo '--- Building Config 2: g++ / -O0 / executable ---'
	@mkdir -p build/config_2
	g++ $(SOURCE_DIR)/main.cpp -c -o build/config_2/main.o -O0 -fno-common
	g++ build/config_2/main.o -o build/config_2/main -O0 -fno-common

