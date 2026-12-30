import os
import io
import re
import sys
import json
import codecs

from PIL import Image

# https://id3.org/id3v2.4.0-structure


###########################################################

# 1024
# 840
# 512
# 300
# 256
# 128

# Visual testing showed that 256 gave the best (or at least one of the best)
# picture quality within the Mazda connect entertainment system.
apic_size = 256

txt_replacements = None

if len(sys.argv) == 2:
    with open(sys.argv[1]) as f:
        txt_replacements = json.load(f)
        print(txt_replacements)


###########################################################

#[TALB] : "It’s… Madness Too: Another 16 Classic Tracks"
#[TALB] : "Last Action Hero: Music From the Original Motion Picture"
#[TALB] : "Tour of Duty 3: The Strongest Popclassics From the 60's: The Platinum Edition"


###########################################################
def chunk2str(chunk) -> str:
    ret = ""
    for c in chunk:
        if len(ret) > 0:
            ret += " "
        ret += f"{c:#02x}"
    return ret

def str2chunk(string : str) -> bytearray:
    return bytes(string, encoding="ISO-8859-1") + int(0).to_bytes()

def filesize(file) -> int:
    current = file.tell()
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(current)
    return size

def synchunsafe32read(chunk) -> int:
    if len(chunk) != 4:
        return None
    value = 0
    for byte in chunk:
        if byte > 0xFF:
            return None
        value *= 0x100
        value += byte
    # print(f"synchunsafe32read({chunk2str(chunk)}): {value=}")
    return value

def synchsafe32read(chunk) -> int:
    if len(chunk) != 4:
        return None
    value = 0
    for synchsafe in chunk:
        if synchsafe > 0x7F:
            return synchunsafe32read(chunk)
        value *= 0x80
        value += synchsafe
    # print(f"synchsafe32read({chunk2str(chunk)}): {value=}")
    return value

def synchsafe32write(length) -> bytearray:
    synch = bytearray(4)
    synch[0] = (length & 0x0FE00000) >> 21
    synch[1] = (length & 0x001FC000) >> 14
    synch[2] = (length & 0x00003F80) >> 7
    synch[3] = (length & 0x0000007F) >> 0
    return synch

def extractstr(chunk) -> str:
    ret = ""
    for byte in chunk:
        if byte == 0:
            return ret
        ret += chr(byte)
    return None




###########################################################
class ID3header:
    def __init__(self):
        self.id = None
        self.major = None
        self.revision = None
        self.version = None
        self.flags = None
        self.length = None
        self.chunk = None
        return

    def parse(self, chunk) -> bool:
        self.chunk = chunk
        ##
        if len(chunk) != 10:
            print("No header")
            return False
        ##
        self.id = chunk[:3].decode(encoding="utf-8")
        if self.id != "ID3":
            print("No ID3 identifier")
            return False
        ##
        self.major = chunk[3]
        self.revision = chunk[4]
        self.version = f"ID3v2.{self.major}.{self.revision}"
        if self.major == 255 or self.revision == 255:
            print("Invalid ID3 version")
            return False
        ##
        self.flags = chunk[5]
        #print(f"{self.flags=}")
        if self.flags != 0:
            print("Header flags not supported yet")
            return False
        ##
        self.length = synchsafe32read(chunk[6:])
        #print(f"{self.length=}")
        if self.length == None or self.length <= 10:
            print("Invalid size in header")
            return False
        return True

    def convert(self, size : int) -> None:
        self.major    = 4
        self.revision = 0
        self.length = size
        #                 "ID3"          major                   revision                   flags              length
        self.chunk = self.chunk[:3] + self.major.to_bytes() + self.revision.to_bytes() + self.chunk[5:6] + synchsafe32write(size)
        return

    def datasize(self) -> int:
        return self.length

    def toArray(self) -> bytearray:
        # Just return the (converted?) chunk
        return self.chunk

    def toString(self) -> str:
        # Only the version seems interresting at the moment
        return self.version




###########################################################
class ID3data:
    def __init__(self, chunk):
        self.chunk = chunk
        return

    def convert(self) -> None:
        # Nothing to do (yet)
        return

    def size(self) -> int:
        return len(self.chunk)

    def toArray(self) -> bytearray:
        # Just return the chunk
        return self.chunk

    def toString(self) -> str:
        return f"{self.chunk}"


class ID3_APIC(ID3data):
    def __init__(self, chunk):
        super().__init__(chunk)
        # https://mutagen-specs.readthedocs.io/en/latest/id3/id3v2.4.0-frames.html#apic
        idx = 0
        ##
        self.enc = chunk[idx]
        idx += 1
        ##
        self.mime = extractstr(chunk[idx:])
        idx += len(self.mime) + 1
        ##
        self.type = chunk[idx]
        idx += 1
        ##
        self.desc = extractstr(chunk[idx:])
        idx += len(self.desc) + 1
        ##
        if chunk[idx] == 0x00:
            # Skip additional description null.
            idx += 1
        ##
        self.hdr = chunk[:idx]
        self.data = chunk[idx:]
        assert self.hdr + self.data == chunk
        return

    def convert(self) -> None:
        global apic_size
        # Gonna use Pillow and fake files to open and convert (aka save) images.
        with Image.open(io.BytesIO(self.data)) as image:
            #
            # APIC Data
            #
            #print(f"++++convertA+++++ {image.info=}")
            # Make square
            width = image.size[0]
            height = image.size[1]
            #print(f"{width=} - {height=}")
            if width < height:
                margin = int((height - width) / 2)
                (left, upper, right, lower) = (20, 20, 100, 100)
                image = image.crop((0, margin, width, margin + width))
            if height < width:
                margin = int((width - height) / 2)
                image = image.crop((margin, 0, margin + height, height))
            # Resize
            if image.size[0] > apic_size:
                image = image.resize(size = (apic_size, apic_size), resample = Image.LANCZOS)
            # Force a non-progressive image (saving a file seems the only way to do that).
            fake_file = io.BytesIO()
            image.save(fake_file, format="JPEG", progressive=False)
            fake_file.seek(0)
            self.data = fake_file.read()

            #
            # APIC Header
            #
            self.enc  = 0
            self.mime = "image/jpeg"
            self.desc = ""
            self.hdr = self.enc.to_bytes() + str2chunk(self.mime) + self.type.to_bytes() + str2chunk(self.desc)
            #print(f"++++convertB+++++ {image.info=}")
        return

    def size(self) -> int:
        return len(self.hdr) + len(self.data)

    def toArray(self) -> bytearray:
        return self.hdr + self.data

    def toString(self) -> str:
        with Image.open(io.BytesIO(self.data)) as image:
            return f" {image.format} | {image.mode} | {image.size}"


class ID3_TXT(ID3data):
    def __init__(self, chunk):
        super().__init__(chunk)
        self.enc = None
        self.txt = None
        self.parse()
        return

    def parse(self):
        #print("TODO: Handle first byte encoding")
        #print("TODO: Split up txt")
        self.enc = int(self.chunk[0])
        if self.enc == 0:
            self.txt = f"{self.chunk[1:].decode(encoding="ISO-8859-1")}"
        elif self.enc == 1:
            self.txt = f"{self.chunk[1:].decode(encoding="utf-16")}"
        else:
            print(f"Unsupported txt encoding: {self.enc=}")
            self.txt = f"{self.chunk[1:]}"
        return

    def convert(self) -> None:
        global txt_replacements
        for json in txt_replacements:
            if re.search(json["original"], self.txt):
                print(f"\"{self.txt}\" -> \"{json["replacement"]}\"")
                self.enc = 0
                self.txt = json["replacement"]
                self.chunk = self.enc.to_bytes() + str2chunk(self.txt)
                print(f"{chunk2str(self.chunk)=}")
                return
        return

    def toArray(self) -> bytearray:
        if len(self.txt) > 1:
            return self.chunk
        return None

    def toString(self) -> str:
        return f"\"{self.txt}\""



###########################################################
class ID3frame:
    def __init__(self):
        self.id = None
        self.length = None
        self.flags = None
        self.data = None
        self.hdr = None
        return

    def header(self, chunk) -> bool:
        ##
        if len(chunk) == 0:
            print("No frame")
            return False
        if chunk[0] == 0x00:
            # Reached padding.
            self.id = "0000"
            self.length = len(chunk)
            return False
        ##
        if len(chunk) != 10:
            print("No frame header")
            return False
        ##
        self.id = chunk[:4].decode(encoding="utf-8")
        if not self.id.isupper() or not self.id.isalnum():
            print(f"WARNING: Invalid frame ID \"{self.id}\"")
        ##
        self.length = synchsafe32read(chunk[4:8])
        if self.length == None or self.length == 0:
            print(f"Invalid frame size {self.length=} [{chunk[4:8]=}]")
            return False

        self.flags = (chunk[8] * 0x100) + chunk[9]
        if self.flags != 0:
            print("Frame flags not supported yet")
            return False
        self.hdr = chunk
        return True

    def payload(self, chunk) -> bool:
        ##
        if len(chunk) != self.length:
            print("Invalid frame payload size")
            return False
        ##
        if self.id == "APIC":
            self.data = ID3_APIC(chunk)
        # elif self.id == "TALB":
        #     self.data = ID3_TALB(chunk)
        elif self.id.startswith("T"):
            self.data = ID3_TXT(chunk)
        else:
            self.data = ID3data(chunk)
        return True

    def convert(self) -> None:
        self.data.convert()
        self.length = self.data.size()
        self.hdr = self.hdr[:4] + synchsafe32write(self.length) + self.hdr[8:]
        return

    def headersize(self) -> int:
        return 10

    def datasize(self) -> int:
        return self.length

    def totalsize(self) -> int:
        return self.headersize() + self.datasize()

    def isPadding(self) -> bool:
        return self.id == "0000"

    def toArray(self) -> bytearray:
        darray = self.data.toArray()
        if darray is None:
            return None
        return self.hdr + darray

    def toString(self) -> str:
        darray = self.data.toArray()
        if darray is None:
            return f"[{self.id}] : None"
        return f"[{self.id}] : {self.data.toString()}"



###########################################################
class ID3file:
    def __init__(self, filename : str):
        self.hdr = None
        self.frames = []
        self.mp3 = None
        with open(filename, "rb") as file:
            size = filesize(file)
            print(f"{size=}")

            self.hdr = ID3header()
            if not self.hdr.parse(file.read(10)):
                raise ValueError('No ID3 header detected.')

            end = file.tell() + self.hdr.datasize()
            while file.tell() < end:
                frame = ID3frame()
                if frame.header(file.read(10)):
                    frame.payload(file.read(frame.datasize()))
                    self.frames.append(frame)
                else:
                    file.seek(end)

            self.mp3 = file.read(size - end)
        return

    def convert(self) -> None:
        for f in self.frames:
            f.convert()
        size = 0
        for f in self.frames:
            size += f.totalsize()
        self.hdr.convert(size)
        return

    def save(self, filename : str):
        with open(filename, "wb") as file:
            file.write(self.hdr.toArray())
            for f in self.frames:
                farray = f.toArray()
                if farray is not None:
                    file.write(farray)
            file.write(self.mp3)
        return

    def toArray(self) -> bytearray:
        ret = self.hdr.toArray()
        for f in self.frames:
            farray = f.toArray()
            if farray is not None:
                ret += farray
        return ret

    def toString(self) -> str:
        ret = f"{self.hdr.toString()}\n"
        for f in self.frames:
            ret += f"{f.toString()}\n"
        return ret


dir_music = "/home/martinb/Music"
dir_apic  = f"{dir_music}/ID3/Match/Apic"
dir_orig  = f"{dir_music}/Originals"







print("\n---- Weird albums")

def handlefile(path):
    name = os.path.basename(path)
    _, extension = os.path.splitext(name)
    if extension == ".mp3":
        if name.startswith("01."):
            print(f"\n{path}")
            try:
                img = ID3file(path)
                print(f"{img.toString()}")
            except Exception as e:
                print(f"{e}")
    return


def loopdirs(root):
    for entry in os.scandir(root):
        if entry.is_file():  # check if it's a file
            handlefile(entry.path)
        if entry.is_dir():
            loopdirs(entry.path)
    return

loopdirs(dir_orig)




print("\n---- ID3v2.3.0 (invalid)")
print("01.Dani_California.mp3")
dani = ID3file(f"{dir_orig}/Red_Hot_Chili_Peppers-Stadium_Arcadium/01.Jupiter/01.Dani_California.mp3")
print(dani.toString())
print("\nconvert")
dani.convert()
print(dani.toString())
dani.save("01.Dani_California_.mp3")
print("\nnew")
dani = ID3file("01.Dani_California_.mp3")
print(dani.toString())

# exit(0)

print("01.Around_The_World.mp3")
around = ID3file(f"{dir_orig}/Red_Hot_Chili_Peppers-Californication/01.Around_The_World.mp3")
print(around.toString())
print("\nconvert")
around.convert()
print(around.toString())
around.save("01.Around_The_World_.mp3")
# print(img.toString())


print("\n---- Hero")
hero = ID3file(f"{dir_orig}/Various-Last_Action_Hero/01.ACDC-Big_Gun.mp3")
print(hero.toString())
hero.convert()
print(hero.toString())
hero.save("01.ACDC-Big_Gun_.mp3")
hero = ID3file("01.ACDC-Big_Gun_.mp3")
print(hero.toString())


print("\n---- Touch")
# Touch: no image
# [APIC] :  JPEG | RGB | (570, 570)
# self.image.info={'jfif': 257, 'jfif_version': (1, 1), 'dpi': (72, 72), 'jfif_unit': 1, 'jfif_density': (72, 72), 'progressive': 1, 'progression': 1}
touch = ID3file(f"{dir_orig}/July_Talk-Touch/01.Picturing_Love.mp3")
print(touch.toString())
touch.convert()
print(touch.toString())
touch.save("01.Picturing_Love_.mp3")

exit(0)

