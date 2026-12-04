#!/usr/bin/env python3
"""Host test of the exact clock-validation block from the patched U-Boot source."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / 'sources/u-boot-ufi-local/drivers/mmc/mtk-sd.c'
text = src.read_text()
begin = text.index('rate = clk_get_rate(&host->src_clk);')
end = text.index('cfg->b_max = 1024;', begin)
block = text[begin:end]
harness = r'''
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
typedef unsigned long ulong;
#define IS_ERR_VALUE(x) ((ulong)(x) >= (ulong)-4095)
#define MIN_BUS_CLK 200000
struct compat { unsigned clk_div_bits; };
struct host { uint32_t src_clk_freq; ulong src_clk; struct compat *dev_comp; };
struct config { uint32_t f_min, f_max; };
static ulong clk_get_rate(ulong *clock) { return *clock; }
static int check(ulong source, unsigned bits, uint32_t maximum,
                 uint32_t *low, uint32_t *high)
{
    struct compat c = { bits };
    struct host h = { 0, source, &c }, *host = &h;
    struct config f = { 0, maximum }, *cfg = &f;
    ulong rate;
''' + block + r'''
    *low = cfg->f_min;
    *high = cfg->f_max;
    return 0;
}
int main(void)
{
    uint32_t lo, hi;
    assert(check(26000000, 12, 400000, &lo, &hi) == 0);
    assert(lo == 200000 && hi == 400000);
    assert(check(200000000, 8, 400000, &lo, &hi) == 0);
    assert(lo == 200000 && hi == 400000);
    assert(check(408000001, 8, 400000, &lo, &hi) == -EINVAL);
    assert(check(500000000, 8, 400000, &lo, &hi) == -EINVAL);
    assert(check(500000000, 12, 400000, &lo, &hi) == 0);
    assert(lo == 200000 && hi == 400000);
    assert(check(26000000, 12, 0, &lo, &hi) == 0);
    assert(hi == 26000000);
    assert(check(26000000, 12, 30000000, &lo, &hi) == 0);
    assert(hi == 26000000);
    assert(check(0, 12, 400000, &lo, &hi) == -EINVAL);
    assert(check((ulong)-EIO, 12, 400000, &lo, &hi) == -EIO);
    assert(check(100000, 12, 400000, &lo, &hi) == -EINVAL);
    assert(check(0x100000000UL, 12, 400000, &lo, &hi) == -EINVAL);
    puts("SD_CLOCK_LIMIT_TESTS_OK (11 cases)");
    return 0;
}
'''
with tempfile.TemporaryDirectory() as tmp:
    c = Path(tmp) / 'test.c'
    exe = Path(tmp) / 'test'
    c.write_text(harness)
    subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra',
                    '-Werror', str(c), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
