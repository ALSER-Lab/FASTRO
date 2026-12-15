# Sample data

| File | Format | Contents |
|---|---|---|
| `illumina.fastr` | FASTR | 5 reads, 310 bases (mean read Q 39.58). Used in the cloud test. |
| `illumina_test2.fastr` | FASTR | 8 reads of 62 bases = 496 bases, some low-quality stretches (mean read Q 34.05). Created for the update test. |
| `test1.fastq` | FASTQ | Small file for the C tool. **Contains one deliberately malformed read** (sequence and quality lengths differ) to show the validation warning. |
| `test2.fastq` | FASTQ | Small clean file. |

These are tiny files meant for testing, not real sequencing runs.
