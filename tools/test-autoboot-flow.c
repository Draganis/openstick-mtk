#include <stdio.h>
#include <assert.h>
#include "../payloads/autoboot-flow.h"

static unsigned calls;
static unsigned fail_at;
static unsigned verified;
static uint32_t loaded[3];

static int test_load(enum boot_file file,
                     uint32_t offset,
                     uint32_t length)
{
    assert(file <= BOOT_KERNEL);
    assert(offset == loaded[file]);
    assert(length > 0);
    assert(length <= 2097152u);
    assert(verified == 0);

    if (++calls == fail_at)
        return -1;

    loaded[file] += length;
    return 0;
}

static int test_verify(enum boot_file file)
{
    for (unsigned i = 0; i < 3; i++)
        assert(loaded[i] == boot_images[i].size);

    assert(file == verified);

    if (++calls == fail_at)
        return -1;

    verified++;
    return 0;
}

int main(void)
{
    const struct boot_ops ops = {
        .load = test_load,
        .verify = test_verify
    };

    for (fail_at = 0; fail_at <= 15; fail_at++) {
        calls = 0;
        verified = 0;

        for (unsigned i = 0; i < 3; i++)
            loaded[i] = 0;

        int rc = autoboot_flow(&ops);

        if (fail_at == 0) {
            assert(rc == 0);
            assert(verified == 3);
            assert(calls == 15);
            puts("AUTOBOOT_FLOW_OK");
        } else {
            assert(rc != 0);
            assert(calls == fail_at);
            printf("FAILURE_%02u_HANDLED rc=%d\n",
                   fail_at, rc);
        }
    }

    puts("ALL_TESTS_PASSED");
    return 0;
}
