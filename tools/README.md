# FASTR lookup-table tool

`fastr_lut.c` parses `dummy_lut.txt` and demonstrates encoding Phred values
(0–93) to stored values (0–62) and decoding them back, including the lossy cap
above Phred 62 and the fixed quality for `N` bases.

```bash
gcc -O2 -Wall -o fastr_lut fastr_lut.c
./fastr_lut dummy_lut.txt
```
Details of the lookup table: [../docs/DATA_FORMATS.md](../docs/DATA_FORMATS.md).
