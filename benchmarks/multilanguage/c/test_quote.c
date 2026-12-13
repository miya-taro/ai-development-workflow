#include "unity.h"
#include "quote.h"

typedef struct {
    const char *name;
    int quantity;
    int unit_price;
    const char *code;
    int total;
} TestCase;

#include "cases_generated.h"

static const TestCase *current_case;

void setUp(void) {}
void tearDown(void) {}

static void test_quote(void)
{
    Quote result = calculate(current_case->quantity, current_case->unit_price);
    TEST_ASSERT_EQUAL_STRING(current_case->code, result.code);
    TEST_ASSERT_EQUAL_INT(current_case->total, result.total);
}

int main(void)
{
    UNITY_BEGIN();
    for (unsigned int i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
        current_case = &cases[i];
        UnityDefaultTestRun(test_quote, current_case->name, __LINE__);
    }
    return UNITY_END();
}
