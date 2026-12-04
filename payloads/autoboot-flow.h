#ifndef AUTOBOOT_FLOW_H
#define AUTOBOOT_FLOW_H

#include <stdint.h>

enum boot_file {
    BOOT_DTB,
    BOOT_INITRD,
    BOOT_KERNEL
};

struct boot_image {
    enum boot_file file;
    uint32_t size;
};

static const struct boot_image boot_images[] = {
    { BOOT_DTB,       14016 },
    { BOOT_INITRD,  1802142 },
    { BOOT_KERNEL,19413000 }
};

struct boot_ops {
    int (*load)(enum boot_file file,
                uint32_t offset,
                uint32_t length);

    int (*verify)(enum boot_file file);
};

static inline int autoboot_flow(const struct boot_ops *ops)
{
    if (!ops || !ops->load || !ops->verify)
        return -1;

    for (unsigned i = 0; i < 3; i++) {
        uint32_t offset = 0;

        while (offset < boot_images[i].size) {
            uint32_t length =
                boot_images[i].size - offset;

            if (length > 2097152u)
                length = 2097152u;

            if (ops->load(boot_images[i].file,
                          offset, length) != 0)
                return 10 + i;

            offset += length;
        }
    }

    for (unsigned i = 0; i < 3; i++) {
        if (ops->verify(boot_images[i].file) != 0)
            return 20 + i;
    }

    return 0;
}

#endif
