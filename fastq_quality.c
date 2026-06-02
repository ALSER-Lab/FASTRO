#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#define MAX_LINE_LENGTH 10000

double qscore_to_accuracy(int qscore) {
    return 100.0 * (1.0 - pow(10.0, -qscore / 10.0));
}

int main() {

    char filename[] = "/Users/dulceosorio/Documents/M.S Project/data/illumina.fastq";

    int threshold = 30;

    FILE *file = fopen(filename, "r");

    if (file == NULL) {
        printf("Error: Could not open FASTQ file.\n");
        return 1;
    }

    char line[MAX_LINE_LENGTH];

    int line_number = 0;
    int read_count = 0;

    int file_min_qscore = 999;
    int file_max_qscore = -1;

    int total_qscore = 0;
    int total_bases = 0;
    int total_low_quality = 0;

    int unique_chars[128] = {0};

    printf("Reading FASTQ file...\n");
    printf("Low-quality threshold: Q%d\n", threshold);

    while (fgets(line, sizeof(line), file)) {

        line_number++;
        line[strcspn(line, "\n")] = '\0';

        if (line_number % 4 == 0) {

            read_count++;

            int read_min_qscore = 999;
            int read_max_qscore = -1;
            int read_total_qscore = 0;
            int read_low_quality = 0;
            int read_length = strlen(line);

            printf("\n========== Read %d ==========\n", read_count);
            printf("Quality Line: %s\n", line);

            for (int i = 0; i < read_length; i++) {

                char quality_char = line[i];
                int ascii_value = (int)quality_char;
                int qscore = ascii_value - 33;

                unique_chars[ascii_value] = 1;

                if (qscore < read_min_qscore) {
                    read_min_qscore = qscore;
                }

                if (qscore > read_max_qscore) {
                    read_max_qscore = qscore;
                }

                if (qscore < file_min_qscore) {
                    file_min_qscore = qscore;
                }

                if (qscore > file_max_qscore) {
                    file_max_qscore = qscore;
                }

                if (qscore < threshold) {
                    read_low_quality++;
                    total_low_quality++;
                }

                read_total_qscore += qscore;
                total_qscore += qscore;
                total_bases++;
            }

            double read_average_qscore = (double)read_total_qscore / read_length;
            double read_average_accuracy = qscore_to_accuracy((int)read_average_qscore);

            printf("Read Length: %d bases\n", read_length);
            printf("Minimum Q-score: %d\n", read_min_qscore);
            printf("Maximum Q-score: %d\n", read_max_qscore);
            printf("Average Q-score: %.2f\n", read_average_qscore);
            printf("Average Accuracy: %.4f%%\n", read_average_accuracy);
            printf("Low-quality bases below Q%d: %d\n", threshold, read_low_quality);
        }
    }

    fclose(file);

    double file_average_qscore = (double)total_qscore / total_bases;
    double file_average_accuracy = qscore_to_accuracy((int)file_average_qscore);
    double low_quality_percentage = ((double)total_low_quality / total_bases) * 100.0;

    printf("\n========== FASTQ FILE SUMMARY ==========\n");
    printf("Total Reads: %d\n", read_count);
    printf("Total Bases Analyzed: %d\n", total_bases);
    printf("File Minimum Q-score: %d\n", file_min_qscore);
    printf("File Maximum Q-score: %d\n", file_max_qscore);
    printf("File Average Q-score: %.2f\n", file_average_qscore);
    printf("File Average Accuracy: %.4f%%\n", file_average_accuracy);
    printf("Total Low-quality Bases Below Q%d: %d\n", threshold, total_low_quality);
    printf("Low-quality Percentage: %.2f%%\n", low_quality_percentage);

    printf("\n========== UNIQUE QUALITY CHARACTERS ==========\n");

    for (int i = 0; i < 128; i++) {
        if (unique_chars[i]) {
            int qscore = i - 33;
            double accuracy = qscore_to_accuracy(qscore);

            printf("Character: %c | ASCII: %d | Q-score: %d | Accuracy: %.4f%%\n",
                   i, i, qscore, accuracy);
        }
    }

    return 0;
}
