<?php
declare(strict_types=1);

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

require_once __DIR__ . '/quote.php';

final class QuoteTest extends TestCase
{
    public static function cases(): iterable
    {
        $plan = json_decode(file_get_contents(dirname(__DIR__) . '/cases.json'), true, flags: JSON_THROW_ON_ERROR);
        foreach ($plan['cases'] as $case) {
            yield '[' . $case['id'] . ']' => [$case];
        }
    }

    #[DataProvider('cases')]
    public function testQuote(array $case): void
    {
        $actual = calculate($case['input']['quantity'], $case['input']['unit_price']);
        $this->assertSame($case['expected'], $actual);
    }
}
