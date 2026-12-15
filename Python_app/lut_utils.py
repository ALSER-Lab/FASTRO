"""
lut_utils.py

Loads the FASTR quality lookup table (dummy_lut.txt format) and provides
encode/decode functions.

The LUT compresses 94 possible Phred quality values (0-93) into 63
storage slots by capping anything above Phred 62 into one shared slot:

    stored_value = min(phred, 62)          (encode)
    phred        = stored_value            (decode; exact for 0-61,
                                             capped/lossy at 62)

'N' bases are a special case: on decode they always get a fixed quality
value from the LUT's 'N' row, regardless of what was stored for them.
"""


class QualityLUT:
    def __init__(self):
        self.encode_table = {}   # phred (0-93)  -> stored (0-62)
        self.decode_table = {}   # stored (0-62) -> phred  (0-62)
        self.n_quality = None    # fixed quality assigned to N bases

    @classmethod
    def load(cls, lut_path):
        lut = cls()
        with open(lut_path, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("N"):
                    parts = line.split()
                    if len(parts) == 2:
                        lut.n_quality = int(parts[1])
                    continue
                parts = line.split()
                if len(parts) == 2:
                    phred, scaled = int(parts[0]), int(parts[1])
                    stored = scaled - 1
                    lut.encode_table[phred] = stored

        for phred, stored in lut.encode_table.items():
            if stored not in lut.decode_table or phred < lut.decode_table[stored]:
                lut.decode_table[stored] = phred

        if lut.n_quality is None:
            raise ValueError(f"LUT file '{lut_path}' is missing the required 'N' row")

        return lut

    def encode(self, phred):
        phred = max(0, min(phred, 93))
        return self.encode_table.get(phred, min(phred, 62))

    def decode(self, stored, is_n_base=False):
        if is_n_base:
            return self.n_quality
        stored = max(0, min(stored, 62))
        return self.decode_table.get(stored, stored)
