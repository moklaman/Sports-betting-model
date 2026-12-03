SYNTHETIC test fixture (invented numbers and ids, NOT SofaScore data). It mirrors the column layout of the
SofaScore Scraper 3.2.0 normalized exports (`ssc export --dataset events|odds --format jsonl`) and exists only to
test data_connectors/sofascore (price-type classification, dedupe, validation). Never import it into data/.
