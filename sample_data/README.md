# Sample data

Small files for trying out the tools. None of them are real full-size sequencing runs.

## Used for the project's results and tests

| File | Format | Contents |
|---|---|---|
| `illumina.fastr` | FASTR | 5 reads, 310 bases (mean read Q 39.58). Used in the cloud test. |
| `illumina_test2.fastr` | FASTR | 8 reads of 62 bases = 496 bases, some low-quality stretches (mean read Q 34.05). Created for the dashboard update test. |
| `test1.fastq` | FASTQ | Small file for the C tool. **Contains one deliberately malformed read** (sequence and quality lengths differ) to show the validation warning. |
| `test2.fastq` | FASTQ | Small clean file. |

## Early example files from the first version of the project

These were created during early development. They were not used for the final
results above, and are kept as extra examples of different FASTQ header styles.

| File | Contents |
|---|---|
| `illumina.fastq` | 5 reads, Illumina-style read names |
| `illumina_sra.fastq` | 5 reads, SRA-style read names (`@SRR...`) |
| `pacbio_clr_sra.fastq` | 5 long reads, PacBio CLR-style names, about 196 KB |
