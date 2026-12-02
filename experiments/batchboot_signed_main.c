#include "batchBoot.h"
#include <inttypes.h>
#include <sys/resource.h>

enum {
    N = 2048,
    WIDTH = 8,
    BLOCK = 22,
    FIRST_VALID = 15,
    LOG_P = 5,
    P = 1 << LOG_P,
    LOG_ROTATION = 12,
    RADIX = 4,
    INPUT_WEIGHT = 42,
    GAP_BOUND = 15,
    GAP_DIGITS = 2,
    TAIL_DIGITS = 5,
    GROUPS = INPUT_WEIGHT + 1,
    DIGITS = INPUT_WEIGHT * GAP_DIGITS + TAIL_DIGITS,
    OUTPUT_WEIGHT = 512,
    LEVELS = 1,
    BASE = 23,
};

struct corrector {
    struct bsk_head_node groups[GROUPS];
    struct bsk_node nodes[DIGITS];
    TRGSW_DFT spectra[DIGITS][7];
    uint32_t widths[GROUPS];
    TRLWE_KS_Key automorphisms[N];
    TorusPolynomial table;
};

struct affine {
    int kernel[WIDTH];
    int bias[WIDTH];
};

struct fixture {
    int queries;
    int packed[N], first[N], activated[N], final[N];
};

static void require(bool ok, const char *message) {
    if (!ok) {
        fprintf(stderr, "%s\n", message);
        exit(EXIT_FAILURE);
    }
}

static uint64_t ticks(clockid_t clock) {
    struct timespec ts;
    require(clock_gettime(clock, &ts) == 0, "clock_gettime failed");
    return (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

static int input_integer(FILE *file) {
    int value;
    require(fscanf(file, "%d", &value) == 1, "incomplete fixture");
    return value;
}

static void read_affine(FILE *file, struct affine *layer) {
    for (int i = 0; i < WIDTH; i++) {
        layer->kernel[i] = input_integer(file);
        require(abs(layer->kernel[i]) == 1, "expected signed unit taps");
    }
    for (int i = 0; i < WIDTH; i++) {
        layer->bias[i] = input_integer(file);
        require(layer->bias[i] >= -1 && layer->bias[i] <= 1, "unexpected bias");
    }
}

static void read_vector(FILE *file, int *vector, int count, int bound) {
    for (int i = 0; i < count; i++) {
        vector[i] = input_integer(file);
        require(vector[i] >= -bound && vector[i] <= bound, "fixture word outside signed range");
    }
}

static TRLWE_Key issue_source(int gaps[GROUPS], int support[INPUT_WEIGHT]) {
    TRLWE_Key key = trlwe_alloc_key(N, 1, ldexp(1.0, -17));
    memset(key->s[0]->coeffs, 0, N * sizeof(Torus));
    int position = 0;
    for (int i = 0; i < INPUT_WEIGHT; i++) {
        gaps[i] = 1 + (int)arc4random_uniform(GAP_BOUND);
        position += gaps[i];
        support[i] = position;
        key->s[0]->coeffs[position] = 1;
    }
    gaps[INPUT_WEIGHT] = position;
    polynomial_torus_to_DFT(key->s_dft[0], key->s[0]);
    return key;
}

static TRLWE_Key issue_target(void) {
    TRLWE_Key key = trlwe_alloc_key(N, 1, ldexp(1.0, -53));
    memset(key->s[0]->coeffs, 0, N * sizeof(Torus));
    for (int count = 0; count < OUTPUT_WEIGHT;) {
        uint32_t position = arc4random_uniform(N);
        if (key->s[0]->coeffs[position] == 0) {
            key->s[0]->coeffs[position] = 1;
            count++;
        }
    }
    polynomial_torus_to_DFT(key->s_dft[0], key->s[0]);
    return key;
}

static TRGSW_DFT fourier_encrypt(TRGSW_Key target, int bit, bool permuted) {
    TRGSW sample = permuted ? tau_trgsw_new_sample(bit, target) : trgsw_new_sample(bit, target);
    TRGSW_DFT fourier = trgsw_alloc_new_DFT_sample(LEVELS, BASE, 1, N);
    trgsw_to_DFT(fourier, sample);
    free_trgsw(sample);
    return fourier;
}

static void issue_corrector(struct corrector *state, TRLWE_Key target, const int gaps[GROUPS],
                            const int lut[P / 2]) {
    TRGSW_Key gadget_key = trgsw_new_key(target, LEVELS, BASE);
    int offset = 0;
    for (int group = 0; group < GROUPS; group++) {
        int width = group == INPUT_WEIGHT ? TAIL_DIGITS : GAP_DIGITS;
        state->groups[group].value = &state->nodes[offset];
        state->groups[group].next = group + 1 < GROUPS ? &state->groups[group + 1] : NULL;
        state->widths[group] = 2 * width;
        int remaining = gaps[group];
        for (int j = 0; j < width; j++, offset++) {
            int digit = remaining % RADIX;
            remaining /= RADIX;
            TRGSW_DFT *samples = state->spectra[offset];
            for (int branch = 0; branch < RADIX; branch++) {
                int bit = digit == (branch + 1) % RADIX;
                samples[branch] = fourier_encrypt(gadget_key, bit, false);
                if (branch < 3) {
                    samples[4 + branch] = fourier_encrypt(gadget_key, bit, true);
                }
            }
            state->nodes[offset] = (struct bsk_node){
                .k0 = &samples[0], .k1 = &samples[1], .k2 = &samples[2], .k3 = &samples[3],
                .tk0 = &samples[4], .tk1 = &samples[5], .tk2 = &samples[6], .tk3 = &samples[3],
                .next = j + 1 < width ? &state->nodes[offset + 1] : NULL,
            };
        }
        require(remaining == 0, "gap exceeded fixed digit budget");
    }
    free_trgsw_key(gadget_key);
    require(offset == DIGITS, "wrong evaluation bank geometry");

    TRLWE_Key permuted = trlwe_alloc_key(N, 1, target->sigma);
    for (int index = 1; index < N; index *= 2) {
        polynomial_permute(permuted->s[0], target->s[0], 2 * index + 1);
        state->automorphisms[index] = trlwe_new_KS_key(target, permuted, LEVELS, BASE);
    }
    free_trlwe_key(permuted);
    state->table = polynomial_new_torus_polynomial(N);
    for (int j = 0; j < N; j++) {
        state->table->coeffs[N - 1 - j] = -int2torus(lut[j / (2 * N / P)], LOG_P);
    }
}

static void free_corrector(struct corrector *state) {
    for (int digit = 0; digit < DIGITS; digit++) {
        for (int branch = 0; branch < 7; branch++) {
            free_trgsw(state->spectra[digit][branch]);
        }
    }
    for (int index = 1; index < N; index *= 2) {
        free_trlwe_ks_key(state->automorphisms[index]);
    }
    free_polynomial(state->table);
    free(state);
}

static size_t write_poly(FILE *file, const void *coefficients, size_t item_size) {
    require(fwrite(coefficients, item_size, N, file) == N, "coefficient serialization failed");
    return item_size * N;
}

static size_t write_spectrum(FILE *file, TRLWE_DFT sample) {
    size_t mask = write_poly(file, sample->a[0]->coeffs, sizeof(double));
    return mask + write_poly(file, sample->b->coeffs, sizeof(double));
}

static void bank_sizes(const struct corrector *state, size_t *blind, size_t *auto_keys) {
    FILE *file = fopen("/dev/null", "wb");
    require(file != NULL, "cannot open serialization sink");
    for (int digit = 0; digit < DIGITS; digit++) {
        for (int branch = 0; branch < 7; branch++) {
            TRGSW_DFT sample = state->spectra[digit][branch];
            for (int row = 0; row < 2 * LEVELS; row++) {
                *blind += write_spectrum(file, sample->samples[row]);
            }
        }
    }
    for (int index = 1; index < N; index *= 2) {
        *auto_keys += write_spectrum(file, state->automorphisms[index]->s[0][0]);
    }
    require(fclose(file) == 0, "coefficient serialization failed to flush");
}

static size_t ciphertext_size(TRLWE ciphertext) {
    FILE *file = fopen("/dev/null", "wb");
    require(file != NULL, "cannot open serialization sink");
    size_t bytes = write_poly(file, ciphertext->a[0]->coeffs, sizeof(Torus));
    bytes += write_poly(file, ciphertext->b->coeffs, sizeof(Torus));
    require(fclose(file) == 0, "coefficient serialization failed to flush");
    return bytes;
}

static void convolve(Torus *out, const Torus *in, const int kernel[WIDTH]) {
    for (int j = 0; j < N; j++) {
        Torus sum = 0;
        for (int tap = 0; tap < WIDTH; tap++) {
            int index = j + tap;
            Torus word = in[index & (N - 1)];
            sum += ((index >= N) ^ (kernel[tap] < 0)) ? -word : word;
        }
        out[j] = sum;
    }
}

static TRLWE run_affine(TRLWE input, const struct affine *layer, int queries, int valid) {
    TRLWE output = trlwe_alloc_new_sample(1, N);
    convolve(output->a[0]->coeffs, input->a[0]->coeffs, layer->kernel);
    convolve(output->b->coeffs, input->b->coeffs, layer->kernel);
    for (int query = 0; query < queries; query++) {
        for (int j = 0; j < valid; j++) {
            output->b->coeffs[query * BLOCK + j] += int2torus(layer->bias[j % WIDTH], LOG_P);
        }
    }
    return output;
}

static double verify_words(TRLWE ciphertext, TRLWE_Key key, const int *expected) {
    TorusPolynomial phase = polynomial_new_torus_polynomial(N);
    trlwe_phase(phase, ciphertext, key);
    Torus max_error = 0;
    for (int j = 0; j < N; j++) {
        Torus target = int2torus(expected[j], LOG_P);
        require(torus2int(phase->coeffs[j], LOG_P) == torus2int(target, LOG_P),
                "decoded phase differs from integer reference");
        Torus delta = phase->coeffs[j] - target;
        Torus magnitude = delta < -delta ? delta : -delta;
        if (magnitude > max_error) max_error = magnitude;
    }
    free_polynomial(phase);
    return ldexp((double)max_error, LOG_P - 64);
}

static void check_rotation(TRLWE affine, const int support[INPUT_WEIGHT], const int *expected,
                           int *min_residual, int *max_residual) {
    int mask[N];
    for (int i = 0; i < N; i++) {
        mask[i] = (int)torus2int(affine->a[0]->coeffs[i], LOG_ROTATION);
    }
    *min_residual = N;
    *max_residual = -N;
    for (int j = 0; j < N; j++) {
        int phase = (int)torus2int(affine->b->coeffs[j], LOG_ROTATION);
        for (int i = 0; i < INPUT_WEIGHT; i++) {
            int difference = j - support[i];
            phase += difference < 0 ? mask[N + difference] : -mask[difference];
        }
        int target = expected[j] * (2 * N / P);
        int error = ((phase - target + N) & (2 * N - 1)) - N;
        require(error >= -63 && error <= 64, "phase left centered lookup window");
        if (error < *min_residual) *min_residual = error;
        if (error > *max_residual) *max_residual = error;
    }
}

static void run_sample(struct corrector *state, const struct affine *first, const struct affine *second,
                       const struct fixture *fixture, TRLWE_Key source, TRLWE_Key target,
                       const int support[INPUT_WEIGHT], bool warmup) {
    uint64_t start = ticks(CLOCK_MONOTONIC);
    TorusPolynomial packed = polynomial_new_torus_polynomial(N);
    for (int i = 0; i < N; i++) packed->coeffs[i] = int2torus(fixture->packed[i], LOG_P);
    TRLWE input = trlwe_new_sample(packed, source);
    free_polynomial(packed);
    uint64_t encrypted = ticks(CLOCK_MONOTONIC);

    uint64_t cpu_start = ticks(CLOCK_PROCESS_CPUTIME_ID);
    TRLWE scores = run_affine(input, first, fixture->queries, FIRST_VALID);
    uint64_t scored = ticks(CLOCK_MONOTONIC);
    TRLWE activated = batch_bootstrap(state->table, scores, state->groups, state->automorphisms,
                                      N, N, 1, LEVELS, BASE, LOG_P, GROUPS, state->widths);
    uint64_t bootstrapped = ticks(CLOCK_MONOTONIC);
    TRLWE output = run_affine(activated, second, fixture->queries, WIDTH);
    uint64_t finished = ticks(CLOCK_MONOTONIC);
    uint64_t cpu_online = ticks(CLOCK_PROCESS_CPUTIME_ID) - cpu_start;

    double final_error = verify_words(output, target, fixture->final);
    uint64_t decoded = ticks(CLOCK_MONOTONIC);
    double input_error = verify_words(input, source, fixture->packed);
    double score_error = verify_words(scores, source, fixture->first);
    double refreshed_error = verify_words(activated, target, fixture->activated);
    int min_residual, max_residual;
    check_rotation(scores, support, fixture->first, &min_residual, &max_residual);

    size_t input_bytes = ciphertext_size(input);
    size_t output_bytes = ciphertext_size(output);
    printf("{\"queries\":%d,\"warmup\":%s,\"encode_encrypt_ns\":%" PRIu64
           ",\"affine1_ns\":%" PRIu64 ",\"activation_ns\":%" PRIu64
           ",\"affine2_ns\":%" PRIu64 ",\"online_ns\":%" PRIu64
           ",\"process_cpu_online_ns\":%" PRIu64 ",\"decrypt_decode_ns\":%" PRIu64
           ",\"input_bytes\":%zu,\"output_bytes\":%zu,\"min_rotation_residual\":%d"
           ",\"max_rotation_residual\":%d,\"raw_input_phase_error_words\":%.12g"
           ",\"raw_score_phase_error_words\":%.12g,\"raw_refreshed_phase_error_words\":%.12g"
           ",\"raw_final_phase_error_words\":%.12g,\"checked_coefficients_per_stage\":%d}\n",
           fixture->queries, warmup ? "true" : "false", encrypted - start, scored - encrypted,
           bootstrapped - scored, finished - bootstrapped, finished - encrypted, cpu_online, decoded - finished,
           input_bytes, output_bytes, min_residual, max_residual, input_error, score_error,
           refreshed_error, final_error, N);
    fflush(stdout);
    free_trlwe(input);
    free_trlwe(scores);
    free_trlwe(activated);
    free_trlwe(output);
}

int main(void) {
    struct affine first, second;
    int lut[P / 2];
    read_affine(stdin, &first);
    read_affine(stdin, &second);
    read_vector(stdin, lut, P / 2, 1);
    int width_count = input_integer(stdin);
    int warmups = input_integer(stdin);
    int trials = input_integer(stdin);
    require(width_count > 0 && width_count <= 2 && warmups >= 0 && trials > 0, "invalid run count");

    int gaps[GROUPS], support[INPUT_WEIGHT];
    uint64_t setup_start = ticks(CLOCK_MONOTONIC);
    TRLWE_Key source = issue_source(gaps, support);
    TRLWE_Key target = issue_target();
    struct corrector *state = calloc(1, sizeof(*state));
    require(state != NULL, "cannot allocate evaluation bank");
    issue_corrector(state, target, gaps, lut);
    uint64_t setup = ticks(CLOCK_MONOTONIC) - setup_start;
    size_t blind = 0, auto_keys = 0;
    bank_sizes(state, &blind, &auto_keys);
    printf("{\"issuance_ns\":%" PRIu64 ",\"radix_digits\":%d,\"automorphism_keys\":11,"
           "\"blind_payload_bytes\":%zu,\"automorphism_payload_bytes\":%zu}\n",
           setup, DIGITS, blind, auto_keys);
    fflush(stdout);
    struct fixture fixture;
    for (int i = 0; i < width_count; i++) {
        fixture.queries = input_integer(stdin);
        require(fixture.queries > 0 && fixture.queries <= N / BLOCK, "invalid query count");
        read_vector(stdin, fixture.packed, N, 1);
        read_vector(stdin, fixture.first, N, 9);
        read_vector(stdin, fixture.activated, N, 1);
        read_vector(stdin, fixture.final, N, 9);
        for (int j = 0; j < warmups + trials; j++) {
            run_sample(state, &first, &second, &fixture, source, target, support, j < warmups);
        }
    }
    struct rusage usage;
    require(getrusage(RUSAGE_SELF, &usage) == 0, "getrusage failed");
    printf("{\"process_peak_rss_bytes\":%ld}\n", usage.ru_maxrss);
    free_corrector(state);
    free_trlwe_key(source);
    free_trlwe_key(target);
    return EXIT_SUCCESS;
}
