/** @file asm/sm83/types.h
    Fixture: SM83 type definitions.
*/
#ifndef ASM_SM83_TYPES_INCLUDE
#define ASM_SM83_TYPES_INCLUDE

/** Marks a function as callable across ROM banks. */
#define BANKED __banked
/** Marks a function as always resident in bank 0. */
#define NONBANKED __nonbanked

/** Smallest unsigned type. */
typedef unsigned char UBYTE;

#endif
