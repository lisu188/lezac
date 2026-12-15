# 1000:2226 reads Pascal strings with 256-byte slots and a 13-slot language bank.
# Extract only the six requested string payloads, never DOS code or the unused tails.
function(lezac_information_text)
    set(image "${CMAKE_CURRENT_LIST_DIR}/../LEZAC.EXE")
    file(SHA256 "${image}" digest)
    if(NOT digest STREQUAL "7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec")
        message(FATAL_ERROR "Unexpected LEZAC.EXE version for the information text bank")
    endif()

    set(table "")
    foreach(language RANGE 0 1)
        string(APPEND table "{\n")
        foreach(slot RANGE 0 2)
            math(EXPR offset "0x770 + 0xaa20 + 0x008a + ${language} * 0xd00 + ${slot} * 0x100")
            file(READ "${image}" size_hex OFFSET ${offset} LIMIT 1 HEX)
            math(EXPR length "0x${size_hex}")
            math(EXPR start "${offset} + 1")
            file(READ "${image}" text OFFSET ${start} LIMIT ${length})
            string(APPEND table "R\"lz(${text})lz\",\n")
        endforeach()
        string(APPEND table "},\n")
    endforeach()
    file(CONFIGURE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/generated/information_text.inc"
         CONTENT "${table}" @ONLY)
endfunction()

lezac_information_text()
