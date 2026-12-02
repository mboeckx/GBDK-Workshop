/** @file gbdk/metasprites.h
    Fixture: metasprite support (test data, not the real GBDK header).
*/
#ifndef _METASPRITES_H
#define _METASPRITES_H

#include <stdint.h>

/** One hardware sprite inside a metasprite.

    Offsets are relative to the previous entry.
*/
typedef struct metasprite_t {
    int8_t  dy;    /**< Y offset */
    int8_t  dx;    /**< X offset */
    uint8_t dtile; /**< Tile offset */
    uint8_t props; /**< Attribute flags */
} metasprite_t;

/** Draws a metasprite.

    @param metasprite  Metasprite description
    @param base_tile   First tile of the sprite sheet in VRAM
    @param base_sprite First hardware sprite to use
    @param x           Screen X
    @param y           Screen Y

    @return Number of hardware sprites used
*/
uint8_t move_metasprite(const metasprite_t *metasprite, uint8_t base_tile, uint8_t base_sprite, uint8_t x, uint8_t y);

#endif
