/** @file stdio.h
    Fixture: basic console I/O.
*/
#ifndef STDIO_INCLUDE
#define STDIO_INCLUDE

/** Prints formatted text to the console.

    Supports a reduced set of conversions: \%d, \%u, \%x, \%c and \%s.

    @param format Format string
    @param ...    Values to format
*/
void printf(const char *format, ...) OLDCALL;

#endif
