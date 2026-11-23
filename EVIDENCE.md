# Evidence

## Phase 2: Image understanding

### Every image is tagged
```
docker compose exec db psql -U postgres -d imagedb -c "SELECT status, count(*) FROM image_metadata GROUP BY status;"
```
status           | count 
----------------+-------
 low_confidence |     1
 ok                      |    39
(2 rows)

### Low-confidence image is flagged
```
docker compose exec db psql -U postgres -d imagedb -c "SELECT file_name, subject_key, confidence, status FROM images i JOIN image_metadata m ON m.image_id=i.id WHERE status='low_confidence';"
```
file_name  | subject_key | confidence |     status     
-------------+-------------+------------+----------------
 hard_01.jpg | other       |        0.1 | low_confidence
(1 row)

### Rerun makes no new AI calls
```
docker compose exec db psql -U postgres -d imagedb -c "SELECT count(*) FROM ai_calls WHERE kind='vision';"
```
count 
-------
   296
(1 row)

```
curl -X POST http://localhost:8000/jobs/classify
```
{"job_id":46,"total":0,"status":"running"}


```
docker compose exec db psql -U postgres -d imagedb -c "SELECT count(*) FROM ai_calls WHERE kind='vision';"
```
count 
-------
   296
(1 row)


### Every AI call has a cost row
```
docker compose exec db psql -U postgres -d imagedb -c "SELECT ok, count(*), sum(cost_usd) FROM ai_calls GROUP BY ok;"
```
ok | count |   sum    
----+-------+----------
 f  |   242 | 0.000000
 t  |    54 | 0.000000
(2 rows)