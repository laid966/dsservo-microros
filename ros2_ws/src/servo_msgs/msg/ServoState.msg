# Full state of a single servo
uint8 id
int16 position           # current position, -1 = read error
int16 speed
int16 voltage            # voltage * 10, e.g. 120 = 12.0V
int16 temperature        # Celsius
uint8 status             # 0 = OK, non-zero = error bitmask
