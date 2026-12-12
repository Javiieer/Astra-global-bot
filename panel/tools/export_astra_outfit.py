"""Export a local, read-only four-direction outfit preview; never copy DAT/SPR into the panel."""
from pathlib import Path
import math, struct, sys, zlib, os


TILE = 32
OUTFIT = 128
DIRECTIONS = ("north", "east", "south", "west")

def outfit_ids(path):
    # This local 8.60 pack uses 32-bit sprite references, frame groups
    # and enhanced animation timings. Base layer only (no dye mask).
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Unexpected DAT size")
    dat = path.read_bytes()
    signature, items, outfits, _, _ = struct.unpack_from("<I4H", dat)
    if signature != 0x4c2c7993 or outfits < OUTFIT or items < 100:
        raise ValueError("Unsupported local 8.60 DAT format")
    pos = 12
    for creature, ids in ((False, range(100, items + 1)), (True, range(1, OUTFIT + 1))):
        for look in ids:
            for _ in range(255):
                attr = dat[pos]
                pos += 1
                if attr == 255:
                    break
                if attr in (0, 8, 9, 25, 28, 29, 32, 34):
                    pos += 2
                elif attr in (21, 24):
                    pos += 4
                elif attr == 38:
                    pos += 16
                elif attr == 33:
                    pos += 12 + struct.unpack_from("<H", dat, pos + 6)[0]
            else:
                raise ValueError("DAT attribute list not terminated")
            groups = dat[pos] if creature else 1
            pos += int(creature)
            if groups not in (1, 2):
                raise ValueError("Invalid DAT frame group count")
            for _ in range(groups):
                group = dat[pos] if creature else 0
                pos += int(creature)
                w, h = dat[pos:pos + 2]
                pos += 2 + (w > 1 or h > 1)
                layers, nx, ny, nz, frames = dat[pos:pos + 5]
                pos += 5
                count = math.prod((w, h, layers, nx, ny, nz, frames))
                if not 0 < count <= 65535:
                    raise ValueError("Invalid DAT dimensions")
                if frames > 1:
                    pos += 6 + 8 * frames
                if pos + 4 * count > len(dat):
                    raise ValueError("DAT sprite references truncated")
                if creature and look == OUTFIT and group == 0:
                    if nx < 4 or max(w, h) > 2:
                        raise ValueError("Unexpected outfit layout")
                    return w, h, [struct.unpack_from(f"<{w*h}I", dat, pos + 4 * direction * w * h * layers) for direction in range(4)]
                pos += 4 * count
    raise ValueError("Outfit idle group not found")


def read_sprite(stream, count, size, sprite_id):
    blank = bytes(TILE * TILE * 4)
    if sprite_id == 0:
        return blank
    if not 0 < sprite_id <= count:
        raise ValueError("Sprite ID outside the SPR index")
    stream.seek(8 + 4 * (sprite_id - 1))
    offset, = struct.unpack("<I", stream.read(4))
    if not offset:
        return blank
    if not 8 + 4 * count <= offset <= size - 5:
        raise ValueError("Sprite offset outside the SPR payload")
    stream.seek(offset + 3)
    length, = struct.unpack("<H", stream.read(2))
    raw = stream.read(length)
    if len(raw) != length or length > 8192:
        raise ValueError("Invalid sprite length")
    # The SPR has no channel flag in its header; try RGB then RGBA with
    # exact run bounds. A candidate must consume the entire record.
    for stride in (3, 4):
        pixels = bytearray(blank)
        cursor = point = 0
        while cursor + 4 <= length:
            clear, colored = struct.unpack_from("<HH", raw, cursor)
            cursor += 4
            point += clear
            if point + colored > TILE*TILE or cursor + colored*stride > length:
                break
            for _ in range(colored):
                pixels[point*4:(point+1)*4] = raw[cursor:cursor+stride] + (b"\xff" if stride == 3 else b"")
                point += 1
                cursor += stride
            if cursor == length and any(pixels[3::4]):
                return pixels
    raise ValueError(f"Invalid pixel runs for sprite {sprite_id}")


def png(width, height, pixels):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + pixels[j:j+width*4] for j in range(0, len(pixels), width*4))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def render(things):
    w, h, sets = outfit_ids(things / "Tibia.dat")
    spr = things / "Tibia.spr"
    size = spr.stat().st_size
    frames = {}
    width, height = w*TILE, h*TILE
    with spr.open("rb") as stream:
        signature, count = struct.unpack("<II", stream.read(8))
        if signature != 0x4c220594 or not 0 < count <= (size - 8)//4:
            raise ValueError("Unsupported local 8.60 SPR format")
        for direction, ids in zip(DIRECTIONS, sets):
            canvas = bytearray(width * height * 4)
            for i, sprite_id in enumerate(ids):
                pixels = read_sprite(stream, count, size, sprite_id)
                x, y = (w-1-i%w)*TILE, (h-1-i//w)*TILE
                for row in range(TILE):
                    start = ((y + row) * width + x) * 4
                    canvas[start:start+TILE*4] = pixels[row*TILE*4:(row+1)*TILE*4]
            used = [(i % width, i // width) for i, alpha in enumerate(canvas[3::4]) if alpha]
            if not used:
                raise ValueError(f"Empty frame: {direction}")
            # Tight crop, preserving the character silhouette without empty 2x2 cells.
            left, top = min(x for x,y in used), min(y for x,y in used)
            right, bottom = max(x for x,y in used)+1, max(y for x,y in used)+1
            crop = b"".join(canvas[(y*width+left)*4:(y*width+right)*4] for y in range(top,bottom))
            frames[direction] = png(right-left, bottom-top, crop)
    return frames


if __name__ == "__main__":
    things = Path(sys.argv[1]).resolve(strict=True)
    frames = render(things)
    target = Path(__file__).resolve().parents[1] / "public" / "astra-preview"
    target.mkdir(parents=True, exist_ok=True)
    for direction, data in frames.items():
        dest = target / f"outfit-128-{direction}.png"
        staged = dest.with_suffix(".tmp")
        staged.write_bytes(data)
        os.replace(staged, dest)
        print(f"{dest.name}: {len(data)} bytes")

