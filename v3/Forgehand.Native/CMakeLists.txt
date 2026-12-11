cmake_minimum_required(VERSION 3.20)
project(Forgehand.Native LANGUAGES CXX)

add_library(Forgehand.Native SHARED
    src/job.cpp
    include/forgehand_native.h
)

target_compile_features(Forgehand.Native PRIVATE cxx_std_17)
target_include_directories(Forgehand.Native PRIVATE include)
if (MSVC)
    target_compile_options(Forgehand.Native PRIVATE /W4 /permissive-)
endif()
set_target_properties(Forgehand.Native PROPERTIES OUTPUT_NAME "Forgehand.Native")
