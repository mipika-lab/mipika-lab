<?php
declare(strict_types=1);
use Boatrace\BoatcastScraper\BoatcastScraper;
require __DIR__ . '/../vendor/autoload.php';
if ($argc !== 4 || !preg_match('/^\d{4}-\d{2}-\d{2}$/', $argv[1]) || (int)$argv[2]<1 || (int)$argv[2]>24 || (int)$argv[3]<1 || (int)$argv[3]>12) {
    fwrite(STDERR, "Usage: php scripts/probe_odds.php YYYY-MM-DD stadium race\n");
    exit(1);
}
try {
    $result = BoatcastScraper::scrapeOdds($argv[1], (int)$argv[2], (int)$argv[3])->getValue();
    if (!is_array($result)) throw new RuntimeException('Unexpected result type');
    foreach ($result as $key => $value) {
        echo json_encode(['key'=>$key,'type'=>gettype($value),'sample'=>is_array($value)?array_slice($value,0,2,true):$value], JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR), PHP_EOL;
    }
} catch (Throwable $e) {
    fwrite(STDERR, $e->getMessage().PHP_EOL);
    exit(1);
}
