<?php
declare(strict_types=1);

function calculate(int $quantity, int $unit_price): array
{
    if ($quantity < 1 || $quantity > 10) {
        return ['code' => 'E-QTY', 'total' => 0];
    }
    if ($unit_price < 0 || $unit_price > 10000) {
        return ['code' => 'E-PRICE', 'total' => 0];
    }
    $total = $quantity * $unit_price;
    if ($total > 50000) {
        return ['code' => 'E-LIMIT', 'total' => 0];
    }
    return ['code' => 'OK', 'total' => $total];
}
