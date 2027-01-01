/* SPDX-License-Identifier: BSD-3-Clause */
/*
 * Sony modem log service, QMI service 230.
 *
 * The modem's SIM tasks send log messages here and wait for each reply. With
 * nobody answering they stop, and the modem watchdog resets the modem with
 * "Task starvation: uim_2". Acknowledge every message. Message text can hold
 * subscriber identifiers, so only its source file and line are printed.
 */
#include <ctype.h>
#include <endian.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <linux/qrtr.h>

#define MLOG_SERVICE	230
#define MLOG_VERSION	1
#define MODEM_NODE	0

#define MSG_LOG		1
#define TLV_FILE	0x03
#define TLV_LINE	0x04

#define QMI_REQUEST	0
#define QMI_RESPONSE	2
#define QMI_HEADER	7

static unsigned int get16(const uint8_t *p)
{
	return p[0] | p[1] << 8;
}

static void put16(uint8_t *p, unsigned int value)
{
	p[0] = value;
	p[1] = value >> 8;
}

/* Find a TLV. Returns its value and length, or NULL if absent or truncated. */
const uint8_t *mlog_tlv(const uint8_t *data, size_t len, uint8_t type, size_t *size)
{
	while (len >= 3) {
		size_t n = get16(data + 1);

		if (n > len - 3)
			break;
		if (data[0] == type) {
			*size = n;
			return data + 3;
		}
		data += 3 + n;
		len -= 3 + n;
	}
	return NULL;
}

/* Build the reply to one packet. Returns its length, or 0 to stay silent. */
size_t mlog_reply(const uint8_t *req, size_t len, uint8_t reply[14])
{
	unsigned int msg;

	if (len < QMI_HEADER || req[0] != QMI_REQUEST ||
	    get16(req + 5) != len - QMI_HEADER)
		return 0;

	msg = get16(req + 3);
	reply[0] = QMI_RESPONSE;
	memcpy(reply + 1, req + 1, 4);		/* transaction and message */
	put16(reply + 5, 7);
	put16(reply + 8, 4);
	if (msg == MSG_LOG) {
		reply[7] = 0x01;		/* u32 result: 0, accepted */
		memset(reply + 10, 0, 4);
	} else {
		reply[7] = 0x02;		/* standard QMI result */
		put16(reply + 10, 1);		/* failure */
		put16(reply + 12, 94);		/* not supported */
	}
	return 14;
}

/* Describe the origin of a log message without its text. */
void mlog_origin(const uint8_t *req, size_t len, char *out, size_t size)
{
	const uint8_t *file, *line;
	size_t n = 0, file_len = 0, line_len = 0;

	file = mlog_tlv(req + QMI_HEADER, len - QMI_HEADER, TLV_FILE, &file_len);
	line = mlog_tlv(req + QMI_HEADER, len - QMI_HEADER, TLV_LINE, &line_len);
	if (file && file_len >= 2) {
		file_len -= 2;			/* the string's own length */
		for (file += 2; file_len && n + 1 < size; file++, file_len--)
			out[n++] = isalnum(*file) || strchr("._-/", *file) ? *file : '?';
	}
	out[n] = '\0';
	if (line && line_len == 4)
		snprintf(out + n, size - n, ":%u", get16(line) | (unsigned int)get16(line + 2) << 16);
}

#ifndef MLOG_TEST
static int publish(int fd)
{
	struct sockaddr_qrtr addr = { 0 };
	struct qrtr_ctrl_pkt pkt = { 0 };
	socklen_t len = sizeof(addr);

	if (getsockname(fd, (struct sockaddr *)&addr, &len) < 0)
		return -1;
	pkt.cmd = htole32(QRTR_TYPE_NEW_SERVER);
	pkt.server.service = htole32(MLOG_SERVICE);
	pkt.server.instance = htole32(MLOG_VERSION);
	pkt.server.node = htole32(addr.sq_node);
	pkt.server.port = htole32(addr.sq_port);
	addr.sq_port = QRTR_PORT_CTRL;
	return sendto(fd, &pkt, sizeof(pkt), 0, (struct sockaddr *)&addr, sizeof(addr)) < 0 ? -1 : 0;
}

int main(void)
{
	static uint8_t buf[65536];
	int fd = socket(AF_QIPCRTR, SOCK_DGRAM | SOCK_CLOEXEC, 0);

	if (fd < 0 || publish(fd) < 0) {
		perror("cannot publish the modem log service");
		return 1;
	}

	for (;;) {
		struct sockaddr_qrtr from = { 0 };
		socklen_t from_len = sizeof(from);
		uint8_t reply[14];
		char origin[80];
		size_t reply_len;
		ssize_t n = recvfrom(fd, buf, sizeof(buf), 0, (struct sockaddr *)&from, &from_len);

		if (n < 0) {
			if (errno == EINTR)
				continue;
			perror("receive failed");
			return 1;
		}
		/* Name server notices and local clients are not log messages. */
		if (from.sq_port == QRTR_PORT_CTRL || from.sq_node != MODEM_NODE)
			continue;
		reply_len = mlog_reply(buf, n, reply);
		if (!reply_len)
			continue;
		/* The modem may have restarted since. It will ask again. */
		if (sendto(fd, reply, reply_len, 0, (struct sockaddr *)&from, sizeof(from)) < 0)
			perror("reply failed");
		if (get16(buf + 3) == MSG_LOG) {
			mlog_origin(buf, n, origin, sizeof(origin));
			fprintf(stderr, "modem message from %s\n", *origin ? origin : "unknown source");
		} else {
			fprintf(stderr, "unsupported request %u\n", get16(buf + 3));
		}
	}
}
#endif
