/** @file gb/gb.h
    Fixture: Game Boy specific functions (test data, not the real GBDK header).
*/
#ifndef _GB_H
#define _GB_H

#include <types.h>
#include <stdint.h>

/** Joypad bit for the right direction.
    @see joypad()
*/
#define J_RIGHT      0x01U
/** Joypad bit for the A button. */
#define J_A          0x10U

/** Shows the sprite layer. */
#define SHOW_SPRITES \
    LCDC_REG|=LCDCF_OBJON

/** Joypad input sample.

    Reads the current joypad state once.

    @return Bitmask of pressed buttons, compare with
    @ref J_RIGHT, @ref J_A and friends.

    Example:
    @code
    if (joypad() & J_A) {
        jump();
    }
    @endcode
*/
uint8_t joypad(void) PRESERVES_REGS(b, c, h, l);

/** Waits for the next vertical blank.

    @note Interrupts must be enabled or this never returns.
    @see joypad
*/
void vsync(void) PRESERVES_REGS(b, c, d, e, h, l);

/** Copies tile data into VRAM for the sprite layer.

    @param first_tile  Index of the first tile to write
    @param nb_tiles    How many tiles to write
    @param data        Pointer to 2bpp tile data (16 bytes per tile)

    @warning Writes outside of VBlank are lost when the LCD is busy.
*/
void set_sprite_data(uint8_t first_tile, uint8_t nb_tiles, const uint8_t *data) OLDCALL PRESERVES_REGS(b, c);

/** Moves a hardware sprite.
    @param nb  Sprite number (0-39)
    @param x   X position in screen pixels + 8
    @param y   Y position in screen pixels + 16
*/
inline void move_sprite(uint8_t nb, uint8_t x, uint8_t y) {
    (void)nb; (void)x; (void)y;
}

/** Function called from a different ROM bank.
    @param msg Text to print
    @deprecated Use print_text() instead.
*/
void banked_print(const char *msg) BANKED;

#define __REG extern volatile SFR

/** LCD control register */
__REG LCDC_REG;

/** Sprite attribute entry
    @param y    Y position
    @param x    X position

    Used to fill the shadow OAM. Fields follow the hardware layout.
*/
typedef struct OAM_item_t {
    uint8_t y, x;
    uint8_t tile;
    uint8_t prop;
} OAM_item_t;

/** Current ROM bank selected in the 0x4000-0x7FFF window. */
extern volatile uint8_t _current_bank;

/** Shadow OAM buffer.

    | Byte | Meaning |
    |------|---------|
    | 0    | Y       |
    | 1    | X       |
*/
extern uint8_t shadow_OAM[160];

/** Interrupt handler pointer. */
typedef void (*int_handler)(void) NONBANKED;

/** Screen modes. */
typedef enum {
    MODE_HBLANK = 0, /**< Horizontal blank */
    MODE_VBLANK,     /**< Vertical blank */
    MODE_OAM = 2     /**< OAM scan */
} screen_mode_t;

#endif
