#ifndef QUOTE_H
#define QUOTE_H

typedef struct {
    const char *code;
    int total;
} Quote;

Quote calculate(int quantity, int unit_price);

#endif
