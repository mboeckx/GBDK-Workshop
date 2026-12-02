#include <gb/gb.h>
#include <gbdk/metasprites.h>

/* vsync mentioned in a comment should not count: vsync */
void main(void) {
    SHOW_SPRITES;
    while (1) {
        if (joypad() & J_A) move_metasprite(0, 0, 0, 8, 16);
        vsync();
    }
}
