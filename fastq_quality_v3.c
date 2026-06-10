#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#define MAX_LINE_LENGTH 200000

double qscore_to_accuracy(int qscore) {
    return 100.0 * (1.0 - pow(10.0, -qscore / 10.0));
}

void print_usage() {
    printf("Usage:\n");
    printf("./fastq_quality_v4 -i input.fastq -t 30 -u -csv results.csv -filter filtered.fastq\n\n");
    printf("Options:\n");
    printf("-i       Input FASTQ file\n");
    printf("-t       Quality threshold, default Q30\n");
    printf("-u       Print unique quality characters per read\n");
    printf("-csv     Save results to CSV file\n");
    printf("-filter  Create filtered FASTQ file by removing bases below threshold\n");
}

int main(int argc, char *argv[]) {

    char input_file[500] = "";
    char csv_file[500] = "";
    char filtered_file[500] = "";

    int threshold = 30;
    int show_unique_per_read = 0;
    int save_csv = 0;
    int save_filtered = 0;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-i") == 0 && i + 1 < argc) {
            strcpy(input_file, argv[++i]);
        } else if (strcmp(argv[i], "-t") == 0 && i + 1 < argc) {
            threshold = atoi(argv[++i]);
        } else if (strcmp(argv[i], "-u") == 0) {
            show_unique_per_read = 1;
        } else if (strcmp(argv[i], "-csv") == 0 && i + 1 < argc) {
            strcpy(csv_file, argv[++i]);
            save_csv = 1;
        } else if (strcmp(argv[i], "-filter") == 0 && i + 1 < argc) {
            strcpy(filtered_file, argv[++i]);
            save_filtered = 1;
        } else {
            print_usage();
            return 1;
        }
    }

    if (strlen(input_file) == 0) {
        print_usage();
        return 1;
    }

    FILE *file = fopen(input_file, "r");

    if (file == NULL) {
        printf("Error: Could not open FASTQ file.\n");
        return 1;
    }

    FILE *csv = NULL;
    if (save_csv) {
        csv = fopen(csv_file, "w");
        if (csv == NULL) {
            printf("Error: Could not create CSV file.\n");
            fclose(file);
            return 1;
        }

        fprintf(csv, "Read Number,Read Length,Min Q-score,Max Q-score,Average Q-score,Average Accuracy,Low Quality Count,Low Quality Percentage,Unique Characters\n");
    }

    FILE *filtered = NULL;
    if (save_filtered) {
        filtered = fopen(filtered_file, "w");
        if (filtered == NULL) {
            printf("Error: Could not create filtered FASTQ file.\n");
            fclose(file);
            if (csv != NULL) fclose(csv);
            return 1;
        }
    }

    char header[MAX_LINE_LENGTH];
    char sequence[MAX_LINE_LENGTH];
    char plus[MAX_LINE_LENGTH];
    char quality[MAX_LINE_LENGTH];

    int read_count = 0;
    long total_bases = 0;
    long total_low_quality = 0;
    long total_qscore = 0;

    int file_min_qscore = 999;
    int file_max_qscore = -1;
    int file_unique_chars[128] = {0};

    printf("\nReading FASTQ file: %s\n", input_file);
    printf("Low-quality threshold: Q%d\n", threshold);

    while (
        fgets(header, sizeof(header), file) &&
        fgets(sequence, sizeof(sequence), file) &&
        fgets(plus, sizeof(plus), file) &&
        fgets(quality, sizeof(quality), file)
    ) {
        read_count++;

        header[strcspn(header, "\n")] = '\0';
        sequence[strcspn(sequence, "\n")] = '\0';
        plus[strcspn(plus, "\n")] = '\0';
        quality[strcspn(quality, "\n")] = '\0';

        int read_length = strlen(quality);
        int read_min_qscore = 999;
        int read_max_qscore = -1;
        int read_total_qscore = 0;
        int read_low_quality = 0;
        int read_unique_chars[128] = {0};

        char unique_string[300] = "";
        char filtered_sequence[MAX_LINE_LENGTH] = "";
        char filtered_quality[MAX_LINE_LENGTH] = "";

        int filtered_index = 0;

        printf("\n========== Read %d ==========\n", read_count);
        printf("Header: %s\n", header);
        printf("Read Length: %d bases\n", read_length);

        for (int i = 0; i < read_length; i++) {
            char quality_char = quality[i];
            int ascii_value = (int)quality_char;
            int qscore = ascii_value - 33;

            read_unique_chars[ascii_value] = 1;
            file_unique_chars[ascii_value] = 1;

            if (qscore < read_min_qscore) read_min_qscore = qscore;
            if (qscore > read_max_qscore) read_max_qscore = qscore;

            if (qscore < file_min_qscore) file_min_qscore = qscore;
            if (qscore > file_max_qscore) file_max_qscore = qscore;

            if (qscore < threshold) {
                read_low_quality++;
                total_low_quality++;
            } else {
                filtered_sequence[filtered_index] = sequence[i];
                filtered_quality[filtered_index] = quality[i];
                filtered_index++;
            }

            read_total_qscore += qscore;
            total_qscore += qscore;
            total_bases++;
        }

        filtered_sequence[filtered_index] = '\0';
        filtered_quality[filtered_index] = '\0';

        double read_avg_qscore = (double)read_total_qscore / read_length;
        double read_avg_accuracy = qscore_to_accuracy((int)read_avg_qscore);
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

                char temp[20];
                sprintf(temp, "%c ", i);
                strcat(unique_string, temp);
            }
        }

        printf("\n");

        if (show_unique_per_read) {
            for (int i = 0; i < 128; i++) {
                if (read_unique_chars[i]) {
                    int qscore = i - 33;
                    double accuracy = qscore_to_accuracy(qscore);

                    printf("  Character: %c | ASCII: %d | Q-score: %d | Quality Rate: %.4f%%\n", i, i, qscore, accuracy);
                }
            }
        }


        if (save_csv) {
            fprintf(csv, "%d,%d,%d,%d,%.2f,%.4f,%d,%.2f,%s\n",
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

        if (save_filtered) {
            fprintf(filtered, "%s\n", header);
            fprintf(filtered, "%s\n", filtered_sequence);
            fprintf(filtered, "%s\n", plus);
            fprintf(filtered, "%s\n", filtered_quality);
        }
    }

    fclose(file);

    if (csv != NULL) fclose(csv);
    if (filtered != NULL) fclose(filtered);

    double file_avg_qscore = (double)total_qscore / total_bases;
    double file_avg_accuracy = qscore_to_accuracy((int)file_avg_qscore);
    double file_low_quality_percentage = ((double)total_low_quality / total_bases) * 100.0;

    printf("\n========== FASTQ FILE SUMMARY ==========\n");
    printf("Total Reads: %d\n", read_count);
    printf("Total Bases Analyzed: %ld\n", total_bases);
    printf("File Minimum Q-score: %d\n", file_min_qscore);
    printf("File Maximum Q-score: %d\n", file_max_qscore);
    printf("File Q-score Range: %d - %d\n", file_min_qscore, file_max_qscore);
    printf("File Average Q-score: %.2f\n", file_avg_qscore);
    printf("File Average Accuracy: %.4f%%\n", file_avg_accuracy);
    printf("Total Low-quality Bases Below Q%d: %ld\n", threshold, total_low_quality);
    printf("Low-quality Percentage: %.2f%%\n", file_low_quality_percentage);

    printf("\n========== UNIQUE QUALITY CHARACTERS IN FILE ==========\n");

    for (int i = 0; i < 128; i++) {
        if (file_unique_chars[i]) {
            int qscore = i - 33;
            double accuracy = qscore_to_accuracy(qscore);

            printf("Character: %c | ASCII: %d | Q-score: %d | Quality Rate: %.4f%%\n",
                   i, i, qscore, accuracy);
        }
    }

    if (save_csv) {
        printf("\nCSV report created: %s\n", csv_file);
    }

    if (save_filtered) {
        printf("Filtered FASTQ file created: %s\n", filtered_file);
    }

    return 0;
}