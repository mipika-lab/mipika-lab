<?php
declare(strict_types=1);

// Offline adapter: no HTTP requests, credentials or publishing.
function normalizeBvpOdds(array $input): array {
    $spec = [
        'trifecta' => [3, false, false], 'trio' => [3, true, false],
        'exacta' => [2, false, false], 'quinella' => [2, true, false],
        'quinella_place' => [2, true, true], 'win' => [1, false, false],
        'place' => [1, false, true],
    ];
    $number = static function ($value): ?float {
        if ($value === null) return null;
        if ((!is_int($value) && !is_float($value)) || !is_finite((float)$value) || $value < 0) {
            throw new InvalidArgumentException('Invalid odds value');
        }
        return (float)$value;
    };
    $result = [];
    foreach ($spec as $market => [$depth, $sorted, $range]) {
        $result[$market] = [];
        $walk = function (array $boats) use (&$walk, &$result, $input, $market, $depth, $sorted, $range, $number): void {
            if (count($boats) < $depth) {
                foreach (range(1, 6) as $boat) {
                    if (in_array($boat, $boats, true) || ($sorted && $boats && $boat <= end($boats))) continue;
                    $walk([...$boats, $boat]);
                }
                return;
            }
            $node = $input[$market] ?? [];
            foreach ($boats as $boat) {
                if (!is_array($node) || !array_key_exists($boat, $node)) {
                    throw new InvalidArgumentException('Missing combination: '.$market.' '.implode('-', $boats));
                }
                $node = $node[$boat];
            }
            if ($range) {
                if (!is_array($node) || !array_key_exists('lower_limit', $node) || !array_key_exists('upper_limit', $node)) {
                    throw new InvalidArgumentException('Invalid odds range');
                }
                $low = $number($node['lower_limit']);
                $high = $number($node['upper_limit']);
                if (($low === null) !== ($high === null) || ($low !== null && $low > $high)) {
                    throw new InvalidArgumentException('Inconsistent odds range');
                }
                $node = ['lower_limit' => $low, 'upper_limit' => $high];
            } else {
                $node = $number($node);
            }
            $result[$market][implode('-', $boats)] = $node;
        };
        $walk([]);
    }
    return $result;
}
