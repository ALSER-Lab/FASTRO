#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_LINE_LENGTH 10000

int main() {

    // Path to your FASTQ file
    char filename[] = "/Users/dulceosorio/Documents/M.S Project/data/illumina.fastq";

    FILE *file = fopen(filename, "r");

    if (file == NULL) {
        printf("Error opening FASTQ file.\n");
        return 1;
    }

    char line[MAX_LINE_LENGTH];

    int line_number = 0;
    int read_count = 0;

    int min_qscore = 999;
    int max_qscore = -1;

    int total_qscore = 0;
    int total_bases = 0;

    // Store unique ASCII characters
    int unique_chars[128] = {0};

    printf("Reading FASTQ file...\n");

    while (fgets(line, sizeof(line), file)) {

        line_number++;

        // Remove newline character
        line[strcspn(line, "\n")] = '\0';

        // Every 4th line is the quality score line
        if (line_number % 4 == 0) {

            read_count++;

            printf("\nRead %d Quality Line:\n", read_count);
            printf("%s\n", line);

            for (int i = 0; i < strlen(line); i++) {

                char quality_char = line[i];

                // Convert ASCII character to Q-score
                int qscore = (int)quality_char - 33;

                // Save unique character
                unique_chars[(int)quality_char] = 1;

                // Update min and max Q-score
                if (qscore < min_qscore) {
                    min_qscore = qscore;
                }

                if (qscore > max_qscore) {
                    max_qscore = qscore;
                }

                total_qscore += qscore;
                total_bases++;
            }
        }
    }

    fclose(file);

    // Calculate average Q-score
    double average_qscore = (double)total_qscore / total_bases;

    printf("\n========== FASTQ FILE SUMMARY ==========\n");

    printf("Total Reads: %d\n", read_count);
    printf("Total Bases Analyzed: %d\n", total_bases);

    printf("Minimum Q-score: %d\n", min_qscore);
    printf("Maximum Q-score: %d\n", max_qscore);

    printf("Average Q-score: %.2f\n", average_qscore);

    printf("\nUnique Quality Characters Found:\n");

    for (int i = 0; i < 128; i++) {

        if (unique_chars[i]) {

            printf("Character: %c | ASCII: %d | Q-score: %d\n",
                   i,
                   i,
                   i - 33);
        }
    }

    return 0;
}
