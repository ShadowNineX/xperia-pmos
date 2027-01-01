/* Exercise the message handling with synthetic packets only. */
#define MLOG_TEST
#include "mlog-service.c"
#include <assert.h>

int main(void)
{
	static const uint8_t log[] = {
		0, 0x34, 0x12, 1, 0, 28, 0,
		0x03, 7, 0, 5, 0, 'u', 'i', 'm', '.', 'c',
		0x04, 4, 0, 0x2c, 1, 0, 0,
		0x06, 8, 0, 6, 0, 's', 'e', 'c', 'r', 'e', 't',
	};
	static const uint8_t accepted[] = { 2, 0x34, 0x12, 1, 0, 7, 0, 1, 4, 0, 0, 0, 0, 0 };
	static const uint8_t refused[] = { 2, 1, 0, 2, 0, 7, 0, 2, 4, 0, 1, 0, 94, 0 };
	static const uint8_t filter[] = { 0, 1, 0, 2, 0, 0, 0 };
	uint8_t copy[sizeof(log)], reply[14];
	char origin[80], small[4];
	size_t len;

	assert(mlog_reply(log, sizeof(log), reply) == 14 && !memcmp(reply, accepted, 14));
	mlog_origin(log, sizeof(log), origin, sizeof(origin));
	assert(!strcmp(origin, "uim.c:300"));
	mlog_origin(log, sizeof(log), small, sizeof(small));
	assert(!strcmp(small, "uim"));
	assert(mlog_reply(filter, sizeof(filter), reply) == 14 && !memcmp(reply, refused, 14));

	/* Truncated packets, responses and indications get no reply. */
	for (len = 0; len < sizeof(log); len++)
		assert(!mlog_reply(log, len, reply));
	memcpy(copy, log, sizeof(log));
	copy[0] = 2;
	assert(!mlog_reply(copy, sizeof(copy), reply));
	/* A TLV running past the packet is ignored. */
	copy[8] = 0xff;
	assert(!mlog_tlv(copy + 7, sizeof(copy) - 7, TLV_FILE, &len));
	mlog_origin(copy, sizeof(copy), origin, sizeof(origin));
	assert(!*origin);
	return 0;
}
