<?php
declare(strict_types=1);
use Boatrace\BoatcastScraper\BoatcastScraper;
require __DIR__.'/../vendor/autoload.php';
date_default_timezone_set('Asia/Tokyo');
$date=$argv[1]??date('Y-m-d');
$venue=filter_var($argv[2]??null,FILTER_VALIDATE_INT);
$race=filter_var($argv[3]??null,FILTER_VALIDATE_INT);
if (!preg_match('/^\d{4}-\d{2}-\d{2}$/',$date)||$venue<1||$venue>24||$race<1||$race>12) {
    fwrite(STDERR,"Usage: php scripts/collect_odds_v2.php YYYY-MM-DD venue race\n"); exit(1);
}
$types=['trifecta'=>3,'trio'=>3,'exacta'=>2,'quinella'=>2,'quinella_place'=>2,'win'=>1,'place'=>1];
function flatten(array $node,int $depth,bool $range,array $prefix=[],array &$rejected=[]): array {
    $out=[];
    foreach($node as $key=>$value){
        if(!preg_match('/^[1-6]$/',(string)$key)||in_array((int)$key,$prefix,true))continue;
        $path=[...$prefix,(int)$key];
        if($depth>1){if(is_array($value))$out+=flatten($value,$depth-1,$range,$path,$rejected);continue;}
        $lo=$range&&is_array($value)?($value['lower_limit']??null):$value;
        $hi=$range&&is_array($value)?($value['upper_limit']??null):$value;
        if(!is_numeric($lo)||!is_numeric($hi)||!is_finite((float)$lo)||!is_finite((float)$hi)||$lo<=0||$hi<$lo){$rejected[implode('-',$path)]=$value;continue;}
        $out[implode('-',$path)]=['lower'=>(float)$lo,'upper'=>(float)$hi];
    }
    return $out;
}
try{
    $raw=BoatcastScraper::scrapeOdds($date,$venue,$race)->getValue();
    if(!is_array($raw))throw new RuntimeException('Invalid response');
    $odds=[];$counts=[];$diagnostics=[];
    foreach($types as $type=>$depth){
        $rejected=[];
        $odds[$type]=flatten(is_array($raw[$type]??null)?$raw[$type]:[],$depth,in_array($type,['place','quinella_place'],true),[],$rejected);
        $diagnostics[$type]=['raw_keys'=>array_keys(is_array($raw[$type]??null)?$raw[$type]:[]),'rejected'=>$rejected];
        $counts[$type]=count($odds[$type]);
    }
    if(array_sum($counts)===0){
        fwrite(STDERR,'Empty odds diagnostics: '.json_encode(['date'=>$date,'venue'=>$venue,'race'=>$race,'raw_keys'=>array_keys($raw),'sources'=>$raw['sources']??[],'is_fixed'=>$raw['is_fixed']??null,'types'=>$diagnostics],JSON_INVALID_UTF8_SUBSTITUTE|JSON_PARTIAL_OUTPUT_ON_ERROR).PHP_EOL);
        throw new RuntimeException('No valid odds');
    }
    $data=['schema_version'=>1,'date'=>$date,'venue'=>$venue,'race'=>$race,'checked_at'=>date(DATE_ATOM),'is_fixed'=>$raw['is_fixed']??null,'sources'=>$raw['sources']??[],'counts'=>$counts,'diagnostics'=>$diagnostics,'odds'=>$odds];
    $dir=dirname(__DIR__).'/data/odds_v2/'.str_replace('-','',$date);
    if(!is_dir($dir)&&!mkdir($dir,0775,true)&&!is_dir($dir))throw new RuntimeException('Cannot create directory');
    $path=$dir.'/'.sprintf('%02d-%02d.json',$venue,$race);
    $tmp=tempnam($dir,'odds-');
    if($tmp===false)throw new RuntimeException('Cannot create temp file');
    try{
        if(file_put_contents($tmp,json_encode($data,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR))===false||!rename($tmp,$path))throw new RuntimeException('Cannot save snapshot');
    }finally{if(is_file($tmp))unlink($tmp);}
    echo json_encode($counts,JSON_THROW_ON_ERROR),PHP_EOL;
    $expected=['trifecta'=>120,'trio'=>20,'exacta'=>30,'quinella'=>15,'quinella_place'=>15,'win'=>6,'place'=>6];
    if($counts!==$expected) echo 'Incomplete odds diagnostics: ',json_encode($diagnostics,JSON_THROW_ON_ERROR),PHP_EOL;
}catch(Throwable $e){fwrite(STDERR,$e->getMessage().PHP_EOL);exit(1);}
