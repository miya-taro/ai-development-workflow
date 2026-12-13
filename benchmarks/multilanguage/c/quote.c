#include "quote.h"

Quote calculate(int quantity, int unit_price)
{
    if (quantity < 1 || quantity > 10) {
        return (Quote){"E-QTY", 0};
    }
    if (unit_price < 0 || unit_price > 10000) {
        return (Quote){"E-PRICE", 0};
    }
    int total = quantity * unit_price;
    if (total > 50000) {
        return (Quote){"E-LIMIT", 0};
    }
    return (Quote){"OK", total};
}
