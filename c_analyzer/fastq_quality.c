#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <getopt.h>
#include <errno.h>

#define INITIAL_FILE_CAPACITY 8

static double qscore_to_accuracy(double qscore) {
    return 100.0 * (1.0 - pow(10.0, -qscore / 10.0));
}

static void print_usage(const char *prog_name) {
    printf("FASTQ Quality Analyzer\n\n");
    printf("Usage:\n");
    printf("  %s -i input.fastq [-i input2.fastq ...] [OPTIONS]\n\n", prog_name);
    printf("Required:\n");
    printf("  -i, --input FILE       Input FASTQ file (repeatable for multiple files)\n\n");
    printf("Options:\n");
    printf("  -t, --threshold N      Quality threshold (default: 30)\n");
    printf("  -u, --unique           Print unique quality characters per read\n");
    printf("      --csv FILE         Save per-read results to a CSV file\n");
    printf("      --filter FILE      Write a filtered FASTQ (bases below threshold removed)\n");
    printf("  -h, --help             Show this help message and exit\n\n");
    printf("Example:\n");
    printf("  %s -i reads.fastq -t 30 -u --csv results.csv --filter filtered.fastq\n",
           prog_name);
}

typedef struct {
    long read_count;
    long total_bases;
    long total_low_quality;
    long long total_qscore;
    int min_qscore;
    int max_qscore;
    int unique_chars[128];
} quality_stats_t;

static void stats_init(quality_stats_t *s) {
    memset(s, 0, sizeof(*s));
    s->min_qscore = 999;
    s->max_qscore = -1;
}

static void stats_merge_char_table(int dest[128], const int src[128]) {
    for (int i = 0; i < 128; i++) {
        if (src[i]) dest[i] = 1;
    }
}

static int process_fastq_file(const char *input_file,
                               int threshold,
                               int show_unique_per_read,
                               FILE *csv,
                               FILE *filtered,
                               quality_stats_t *grand) {
    FILE *file = fopen(input_file, "r");
    if (file == NULL) {
        fprintf(stderr, "Error: Could not open FASTQ file '%s': %s\n",
                input_file, strerror(errno));
        return 1;
    }

    quality_stats_t file_stats;
    stats_init(&file_stats);

    char *header = NULL, *sequence = NULL, *plus = NULL, *quality = NULL;
    size_t header_cap = 0, sequence_cap = 0, plus_cap = 0, quality_cap = 0;

    printf("\nReading FASTQ file: %s\n", input_file);
    printf("Low-quality threshold: Q%d\n", threshold);

    int read_count = 0;

    while (getline(&header, &header_cap, file) != -1) {
        if (getline(&sequence, &sequence_cap, file) == -1) {
            fprintf(stderr, "Warning: '%s' ends mid-record (missing sequence line); stopping.\n",
                    input_file);
            break;
        }
        if (getline(&plus, &plus_cap, file) == -1) {
            fprintf(stderr, "Warning: '%s' ends mid-record (missing '+' line); stopping.\n",
                    input_file);
            break;
        }
        if (getline(&quality, &quality_cap, file) == -1) {
            fprintf(stderr, "Warning: '%s' ends mid-record (missing quality line); stopping.\n",
                    input_file);
            break;
        }

        read_count++;

        header[strcspn(header, "\n")] = '\0';
        sequence[strcspn(sequence, "\n")] = '\0';
        plus[strcspn(plus, "\n")] = '\0';
        quality[strcspn(quality, "\n")] = '\0';

        size_t seq_len = strlen(sequence);
        size_t qual_len = strlen(quality);

        if (seq_len != qual_len) {
            fprintf(stderr,
                    "Warning: Read %d in '%s' has mismatched sequence (%zu) "
                    "and quality (%zu) lengths; skipping this read.\n",
                    read_count, input_file, seq_len, qual_len);
            continue;
        }

        int read_length = (int)qual_len;
        if (read_length == 0) {
            fprintf(stderr, "Warning: Read %d in '%s' is empty; skipping.\n",
                    read_count, input_file);
            continue;
        }

        int read_min_qscore = 999;
        int read_max_qscore = -1;
        long read_total_qscore = 0;
        int read_low_quality = 0;
        int read_unique_chars[128] = {0};

        char *unique_string = malloc(3 * 128 + 1);
        unique_string[0] = '\0';

        char *filtered_sequence = NULL;
        char *filtered_quality = NULL;
        int filtered_index = 0;
        if (filtered != NULL) {
            filtered_sequence = malloc((size_t)read_length + 1);
            filtered_quality = malloc((size_t)read_length + 1);
        }

        printf("\n========== Read %d ==========\n", read_count);
        printf("Header: %s\n", header);
        printf("Read Length: %d bases\n", read_length);

        for (int i = 0; i < read_length; i++) {
            unsigned char quality_char = (unsigned char)quality[i];
            int ascii_value = (int)quality_char;
            int qscore = ascii_value - 33;

            if (ascii_value < 128) {
                read_unique_chars[ascii_value] = 1;
                file_stats.unique_chars[ascii_value] = 1;
            }

            if (qscore < read_min_qscore) read_min_qscore = qscore;
            if (qscore > read_max_qscore) read_max_qscore = qscore;
            if (qscore < file_stats.min_qscore) file_stats.min_qscore = qscore;
            if (qscore > file_stats.max_qscore) file_stats.max_qscore = qscore;

            if (qscore < threshold) {
                read_low_quality++;
                file_stats.total_low_quality++;
            } else if (filtered != NULL) {
                filtered_sequence[filtered_index] = sequence[i];
                filtered_quality[filtered_index] = quality[i];
                filtered_index++;
            }

            read_total_qscore += qscore;
            file_stats.total_qscore += qscore;
            file_stats.total_bases++;
        }

        if (filtered != NULL) {
            filtered_sequence[filtered_index] = '\0';
            filtered_quality[filtered_index] = '\0';
        }

        double read_avg_qscore = (double)read_total_qscore / read_length;
        double read_avg_accuracy = qscore_to_accuracy(read_avg_qscore);
        double read_low_quality_percentage = ((double)read_low_quality / read_length) * 100.0;

        printf("Minimum Q-score: %d\n", read_min_qscore);
        printf("Maximum Q-score: %d\n", read_max_qscore);
        printf("Range of Q-scores: %d - %d\n", read_min_qscore, read_max_qscore);
        printf("Average Q-score: %.2f\n", read_avg_qscore);
        printf("Average Accuracy: %.4f%%\n", read_avg_accuracy);
        printf("Low-quality bases below Q%d: %d\n", threshold, read_low_quality);
        printf("Low-quality percentage: %.2f%%\n", read_low_quality_percentage);

        printf("Unique quality characters in this read: ");
        for (int i = 0; i < 128; i++) {
            if (read_unique_chars[i]) {
                printf("%c ", i);
                char temp[4];
                snprintf(temp, sizeof(temp), "%c ", i);
                strcat(unique_string, temp);
            }
        }
        printf("\n");

        if (show_unique_per_read) {
            for (int i = 0; i < 128; i++) {
                if (read_unique_chars[i]) {
                    int qscore = i - 33;
                    double accuracy = qscore_to_accuracy((double)qscore);
                    printf("  Character: %c | ASCII: %d | Q-score: %d | Quality Rate: %.4f%%\n",
                           i, i, qscore, accuracy);
                }
            }
        }

        if (csv != NULL) {
            fprintf(csv, "%s,%d,%d,%d,%d,%.2f,%.4f,%d,%.2f,\"%s\"\n",
                    input_file,
                    read_count,
                    read_length,
                    read_min_qscore,
                    read_max_qscore,
                    read_avg_qscore,
                    read_avg_accuracy,
                    read_low_quality,
                    read_low_quality_percentage,
                    unique_string);
        }

        if (filtered != NULL) {
            fprintf(filtered, "%s\n", header);
            fprintf(filtered, "%s\n", filtered_sequence);
            fprintf(filtered, "%s\n", plus);
            fprintf(filtered, "%s\n", filtered_quality);
            free(filtered_sequence);
            free(filtered_quality);
        }

        free(unique_string);
    }

    free(header);
    free(sequence);
    free(plus);
    free(quality);
    fclose(file);

    file_stats.read_count = read_count;

    printf("\n---------- Summary for %s ----------\n", input_file);
    printf("Total Reads: %ld\n", file_stats.read_count);
    printf("Total Bases Analyzed: %ld\n", file_stats.total_bases);
    if (file_stats.total_bases > 0) {
        double file_avg_qscore = (double)file_stats.total_qscore / file_stats.total_bases;
        double file_avg_accuracy = qscore_to_accuracy(file_avg_qscore);
        double file_low_quality_percentage =
            ((double)file_stats.total_low_quality / file_stats.total_bases) * 100.0;

        printf("File Minimum Q-score: %d\n", file_stats.min_qscore);
        printf("File Maximum Q-score: %d\n", file_stats.max_qscore);
        printf("File Q-score Range: %d - %d\n", file_stats.min_qscore, file_stats.max_qscore);
        printf("File Average Q-score: %.2f\n", file_avg_qscore);
        printf("File Average Accuracy: %.4f%%\n", file_avg_accuracy);
        printf("Total Low-quality Bases Below Q%d: %ld\n", threshold, file_stats.total_low_quality);
        printf("Low-quality Percentage: %.2f%%\n", file_low_quality_percentage);
    } else {
        printf("No bases were analyzed (file had no valid reads).\n");
    }

    grand->read_count     += file_stats.read_count;
    grand->total_bases    += file_stats.total_bases;
    grand->total_low_quality += file_stats.total_low_quality;
    grand->total_qscore   += file_stats.total_qscore;
    if (file_stats.min_qscore < grand->min_qscore) grand->min_qscore = file_stats.min_qscore;
    if (file_stats.max_qscore > grand->max_qscore) grand->max_qscore = file_stats.max_qscore;
    stats_merge_char_table(grand->unique_chars, file_stats.unique_chars);

    return 0;
}

int main(int argc, char *argv[]) {
    char **input_files = malloc(INITIAL_FILE_CAPACITY * sizeof(char *));
    int input_capacity = INITIAL_FILE_CAPACITY;
    int input_count = 0;

    char csv_file[500] = "";
    char filtered_file[500] = "";
    int threshold = 30;
    int show_unique_per_read = 0;
    int save_csv = 0;
    int save_filtered = 0;

    static struct option long_options[] = {
        {"input",     required_argument, 0, 'i'},
        {"threshold", required_argument, 0, 't'},
        {"unique",    no_argument,       0, 'u'},
        {"csv",       required_argument, 0, 1000},
        {"filter",    required_argument, 0, 1001},
        {"help",      no_argument,       0, 'h'},
        {0, 0, 0, 0}
    };

    int opt;
    int option_index = 0;
    while ((opt = getopt_long(argc, argv, "i:t:uh", long_options, &option_index)) != -1) {
        switch (opt) {
            case 'i':
                if (input_count >= input_capacity) {
                    input_capacity *= 2;
                    input_files = realloc(input_files, input_capacity * sizeof(char *));
                }
                input_files[input_count++] = optarg;
                break;
            case 't':
                threshold = atoi(optarg);
                break;
            case 'u':
                show_unique_per_read = 1;
                break;
            case 1000:
                strncpy(csv_file, optarg, sizeof(csv_file) - 1);
                save_csv = 1;
                break;
            case 1001:
                strncpy(filtered_file, optarg, sizeof(filtered_file) - 1);
                save_filtered = 1;
                break;
            case 'h':
                print_usage(argv[0]);
                free(input_files);
                return 0;
            case '?':
                print_usage(argv[0]);
                free(input_files);
                return 1;
            default:
                print_usage(argv[0]);
                free(input_files);
                return 1;
        }
    }

    while (optind < argc) {
        if (input_count >= input_capacity) {
            input_capacity *= 2;
            input_files = realloc(input_files, input_capacity * sizeof(char *));
        }
        input_files[input_count++] = argv[optind++];
    }

    if (input_count == 0) {
        fprintf(stderr, "Error: at least one input FASTQ file is required (-i FILE).\n\n");
        print_usage(argv[0]);
        free(input_files);
        return 1;
    }

    FILE *csv = NULL;
    if (save_csv) {
        csv = fopen(csv_file, "w");
        if (csv == NULL) {
            fprintf(stderr, "Error: Could not create CSV file '%s'.\n", csv_file);
            free(input_files);
            return 1;
        }
        fprintf(csv, "File,Read Number,Read Length,Min Q-score,Max Q-score,"
                      "Average Q-score,Average Accuracy,Low Quality Count,"
                      "Low Quality Percentage,Unique Characters\n");
    }

    FILE *filtered = NULL;
    if (save_filtered) {
        filtered = fopen(filtered_file, "w");
        if (filtered == NULL) {
            fprintf(stderr, "Error: Could not create filtered FASTQ file '%s'.\n", filtered_file);
            if (csv != NULL) fclose(csv);
            free(input_files);
            return 1;
        }
    }

    quality_stats_t grand;
    stats_init(&grand);

    int had_error = 0;
    for (int f = 0; f < input_count; f++) {
        if (process_fastq_file(input_files[f], threshold, show_unique_per_read,
                                csv, filtered, &grand) != 0) {
            had_error = 1;
        }
    }

    if (csv != NULL) fclose(csv);
    if (filtered != NULL) fclose(filtered);

    if (input_count > 1) {
        printf("\n========== COMBINED SUMMARY (%d files) ==========\n", input_count);
        printf("Total Reads: %ld\n", grand.read_count);
        printf("Total Bases Analyzed: %ld\n", grand.total_bases);
        if (grand.total_bases > 0) {
            double avg_qscore = (double)grand.total_qscore / grand.total_bases;
            double avg_accuracy = qscore_to_accuracy(avg_qscore);
            double low_quality_pct = ((double)grand.total_low_quality / grand.total_bases) * 100.0;

            printf("Combined Minimum Q-score: %d\n", grand.min_qscore);
            printf("Combined Maximum Q-score: %d\n", grand.max_qscore);
            printf("Combined Average Q-score: %.2f\n", avg_qscore);
            printf("Combined Average Accuracy: %.4f%%\n", avg_accuracy);
            printf("Combined Low-quality Bases Below Q%d: %ld\n", threshold, grand.total_low_quality);
            printf("Combined Low-quality Percentage: %.2f%%\n", low_quality_pct);
        }

        printf("\n========== UNIQUE QUALITY CHARACTERS ACROSS ALL FILES ==========\n");
        for (int i = 0; i < 128; i++) {
            if (grand.unique_chars[i]) {
                int qscore = i - 33;
                double accuracy = qscore_to_accuracy((double)qscore);
                printf("Character: %c | ASCII: %d | Q-score: %d | Quality Rate: %.4f%%\n",
                       i, i, qscore, accuracy);
            }
        }
    }

    if (save_csv)      printf("\nCSV report created: %s\n", csv_file);
    if (save_filtered) printf("Filtered FASTQ file created: %s\n", filtered_file);

    free(input_files);
    return had_error ? 1 : 0;
}