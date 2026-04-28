cmake_minimum_required(VERSION 3.10)
project(IgorListener)

set(CMAKE_CXX_STANDARD 17)

find_package(CURL REQUIRED)
find_package(PkgConfig REQUIRED)
pkg_check_modules(ALSA REQUIRED alsa)
pkg_check_modules(POCKETSPHINX REQUIRED pocketsphinx)

add_executable(listener main.cpp)
target_include_directories(listener PRIVATE ${ALSA_INCLUDE_DIRS} ${POCKETSPHINX_INCLUDE_DIRS})
target_link_libraries(listener PRIVATE CURL::libcurl ${ALSA_LIBRARIES} ${POCKETSPHINX_LIBRARIES})
