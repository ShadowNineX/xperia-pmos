/* Exercise the parser with synthetic records only. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ta.h"

int main(void)
{
	const uint32_t magic = 0x3bf8e9c1;
	const uint32_t block[0x20000 / 4] = {
		magic, 0, 0,
		9, 3, magic, 0, 0x636261,
		10, UINT32_MAX, magic, 0,
	};
	const char *path = "sample.ta";
	FILE *file = fopen(path, "wb");
	assert(file);
	assert(fwrite(block, sizeof(block), 1, file) == 1);
	assert(fclose(file) == 0);

	assert(ta_load(path) == 0);
	size_t size = 0;
	void *value = ta_get(9, &size);
	assert(value && size == 3 && memcmp(value, "abc", 3) == 0);
	assert(ta_get(10, &size) == NULL);
	assert(ta_get(111, &size) == NULL);
	return 0;
}
