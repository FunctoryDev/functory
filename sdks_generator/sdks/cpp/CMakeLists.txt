cmake_minimum_required(VERSION 3.14)
project(functory_sdk VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(CURL REQUIRED)
find_package(nlohmann_json 3.11.0 REQUIRED)

add_library(functory_sdk INTERFACE)
target_include_directories(functory_sdk INTERFACE include)
target_link_libraries(functory_sdk INTERFACE CURL::libcurl nlohmann_json::nlohmann_json)
