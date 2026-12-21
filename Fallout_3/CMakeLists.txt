add_se_plugin(fo3_linux
    src/addresses.cpp
    src/coexist.cpp
    src/config.cpp
    src/dllmain.cpp
    src/fast_exit.cpp
    src/hashtables.cpp
    src/renderer_lock.cpp
    src/tickfix.cpp
)
target_include_directories(fo3_linux PRIVATE src)
set_target_properties(fo3_linux PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/Fallout_3
    LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/Fallout_3
)
