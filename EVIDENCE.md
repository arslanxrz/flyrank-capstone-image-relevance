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

count 
-------
   296
(1 row)
```

```
curl -X POST http://localhost:8000/jobs/classify

{"job_id":46,"total":0,"status":"running"}
```


```
docker compose exec db psql -U postgres -d imagedb -c "SELECT count(*) FROM ai_calls WHERE kind='vision';"

count 
-------
   296
(1 row)
```


### Every AI call has a cost row
```
docker compose exec db psql -U postgres -d imagedb -c "SELECT ok, count(*), sum(cost_usd) FROM ai_calls GROUP BY ok;"
```
ok | count |   sum    
----+-------+----------

 f  |   242 | 0.000000

 t  |    54 | 0.000000
(2 rows)

## Phase 3: Matching engine

Outputs are trimmed to the relevant fields. Thresholds were still the placeholder values (similarity 0.60, confidence 0.60).

### Guard and ranking tests
```
$ docker compose run --rm api python -m pytest tests -q
24 passed in 0.08s
```

### A fox post ranks a fox image first
`GET /posts/8/images`
```json
{"post_id":8,"expected_subject":"red fox","status":"match",
 "suggestions":[
  {"rank":1,"file_name":"fox_01.jpg","similarity":0.8802,"verdict":"accepted"},
  {"rank":2,"file_name":"fox_10.jpg","similarity":0.7944,"verdict":"accepted"},
  {"rank":3,"file_name":"fox_03.jpg","similarity":0.7922,"verdict":"accepted"}],
 "rejected":[
  {"rank":11,"file_name":"wolf_05.jpg","similarity":0.7026,"reason":"Subject mismatch: expected red fox, detected wolf"},
  {"rank":13,"file_name":"jackal_01.jpg","similarity":0.6831,"reason":"Subject mismatch: expected red fox, detected jackal"}]}
```

### A wolf forced onto a fox post is rejected
`GET /posts/8/images?force_image_id=397`
```json
{"post_id":8,"expected_subject":"red fox","forced":true,"status":"no_confident_match",
 "rejected":[{"file_name":"wolf_06.jpg","subject_key":"wolf","confidence":0.95,"similarity":0.6674,
              "verdict":"rejected","reason":"Subject mismatch: expected red fox, detected wolf"}]}
```
The wolf's similarity (0.667) and confidence (0.95) both passed the placeholder thresholds. Only the subject check rejected it.

### A post about something not in the library gets no match
`GET /posts/99/images` (penguins)
```json
{"post_id":99,"expected_subject":"other","status":"no_confident_match","suggestions":[],
 "rejected":[{"file_name":"fox_01.jpg","similarity":0.598,
              "reason":"Subject not covered: the post is about something the image library cannot identify"}]}
```

### A post that names no species skips the subject check
`GET /posts/11/images`: `expected_subject` is `unspecified`, and `wolf_07.jpg` is the first accepted suggestion (similarity 0.849).

### Known failure: right species, wrong scene
`GET /posts/12/images` (a fox in a desert, no such image exists) returns `"status":"match"` with `fox_05.jpg` at 0.7692. The subject check passes because foxes exist, and 0.7692 is above the placeholder threshold of 0.60. The best wrong score (0.769) is below the lowest correct match seen in the ranking (0.808), so a tuned threshold should be able to reject it. This is fixed in Phase 4.

### Clean errors, no 500s
```
GET /posts/9999/images                  -> 404 {"error":"Post 9999 not found"}
GET /posts/8/images?limit=0             -> 422
GET /posts/8/images?force_image_id=99999 -> 404 {"error":"Image 99999 not found or not embedded"}
```

### Reruns make no new AI calls
```
POST /jobs/embed     -> {"total":0}
POST /jobs/subjects  -> {"total":0}
```
Repeating `GET /posts/8/images` left `suggestions` at 22 rows (the second request updated the same rows).

### Every AI call has a cost row
```
   kind    | ok | count
-----------+----+-------
 embedding | t  |    54
 text      | t  |    14
 vision    | f  |   242
 vision    | t  |    54
```
The failed vision calls are `429` rate-limit attempts from the first tagging runs. They are logged too.

## Phase 4: Production layer

### Evaluation baseline, before tuning
Placeholder thresholds (similarity 0.60, confidence 0.60). `scripts/eval.py` is read-only: it makes no AI calls and writes nothing.

```
$ docker compose run --rm api python -m scripts.eval
similarity threshold 0.60, confidence threshold 0.60

post  expected     correct        answer         sim    result
1     deer         deer_01.jpg    deer_01.jpg    0.857  correct
2     bear         bear_01.jpg    bear_01.jpg    0.875  correct
3     red fox      fox_04.jpg     fox_04.jpg     0.884  correct
4     wolf         wolf_07.jpg    wolf_07.jpg    0.849  correct
5     dog          dog_01.jpg     dog_01.jpg     0.841  correct
6     deer         deer_04.jpg    deer_04.jpg    0.850  correct
7     bear         bear_03.jpg    bear_03.jpg    0.808  correct
8     red fox      fox_01.jpg     fox_01.jpg     0.880  correct
9     dog          dog_07.jpg     dog_07.jpg     0.836  correct
10    jackal       jackal_01.jpg  jackal_01.jpg  0.895  correct
11    unspecified  wolf_07.jpg    wolf_07.jpg    0.849  correct
12    red fox      None           fox_05.jpg     0.769  false_accept
13    red fox      fox_10.jpg     fox_10.jpg     0.864  correct
99    other        None           None           -      correct_refusal

top-1 precision:  12/12 = 100.0%   (wrong image: 0, no match: 0)
correct refusals: 1/2   (false accepts: 1)
```

Precision alone hides the problem. Post 12 (a fox in a desert) has no correct image, but the subject check passes because foxes exist, and 0.769 is above the placeholder threshold, so a wrong image is accepted. The lowest correct score is 0.808 (post 7), so a tuned threshold has room to reject post 12.

### The eval makes no changes
```
docker compose exec db psql -U postgres -d imagedb -c "SELECT (SELECT count(*) FROM ai_calls) AS ai_calls, (SELECT count(*) FROM suggestions) AS suggestions;"

 ai_calls | suggestions 
----------+-------------
      364 |          30
(1 row)


docker compose run --rm api python -m scripts.eval

similarity threshold 0.60, confidence threshold 0.60
post  expected     correct        answer         sim    result
1     deer         deer_01.jpg    deer_01.jpg    0.857  correct
2     bear         bear_01.jpg    bear_01.jpg    0.875  correct
3     red fox      fox_04.jpg     fox_04.jpg     0.884  correct
4     wolf         wolf_07.jpg    wolf_07.jpg    0.849  correct
5     dog          dog_01.jpg     dog_01.jpg     0.841  correct
6     deer         deer_04.jpg    deer_04.jpg    0.850  correct
7     bear         bear_03.jpg    bear_03.jpg    0.808  correct
8     red fox      fox_01.jpg     fox_01.jpg     0.880  correct
9     dog          dog_07.jpg     dog_07.jpg     0.836  correct
10    jackal       jackal_01.jpg  jackal_01.jpg  0.895  correct
11    unspecified  wolf_07.jpg    wolf_07.jpg    0.849  correct
12    red fox      None           fox_05.jpg     0.769  false_accept
13    red fox      fox_10.jpg     fox_10.jpg     0.864  correct
99    other        None           None           -      correct_refusal

top-1 precision:  12/12 = 100.0%   (wrong image: 0, no match: 0)
correct refusals: 1/2   (false accepts: 1)


docker compose exec db psql -U postgres -d imagedb -c "SELECT (SELECT count(*) FROM ai_calls) AS ai_calls, (SELECT count(*) FROM suggestions) AS suggestions;"

 ai_calls | suggestions 
----------+-------------
      364 |          30
(1 row)
```