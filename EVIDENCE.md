# Evidence

| # | Requirement (brief, Section 6) | Proof |
|---|---|---|
| 1 | Vision output is schema-validated, invalid output never trusted | Schema validation |
| 2 | Low-confidence classifications are flagged | Phase 2: low-confidence image |
| 3 | Batch background job with retries | Retries and failure alerts |
| 4 | Costs tracked per call | Every AI call has a cost row |
| 5 | Embeddings stored, posts return ranked suggestions | Phase 3: a fox post ranks a fox first |
| 6 | Equivalent concepts match ("red fox" and "Vulpes vulpes") | Semantic matching |
| 7 | The wolf on a fox post provably fails | A wolf forced onto a fox post |
| 8 | Rejections explain themselves | same section, and Review workflow |
| 9 | "No confident match" with reasons | A post about something not in the library |
| 10 | Database models with the required indexes | Database models and indexes |
| 11 | Validated endpoints, review workflow exists | Review workflow, Validation at the boundary |
| 12 | Labeled eval measures top-1 precision, number in README | Evaluation |
| 13 | README with diagram, required files present | Submission pack |

Shared requirements: layered architecture (Layered architecture), validation at the boundary (Validation at the boundary), failure alert (Retries and failure alerts), persistence and migrations (Database models and indexes; there are no users or tenants, so tenant isolation does not apply), idempotency (Phase 2 and Phase 3 reruns), secrets (Secrets and repository hygiene), cost tracking and budget guard (cost rows, and the budget guard test).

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
72 passed in 1.25s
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

### Threshold tuning

Sweep of the similarity threshold on the main eval set (confidence fixed at 0.60):

```
docker compose run --rm api python -m scripts.eval --sweep

sim    correct   wrong  missed  refused  false_acc  total
0.60   12        0      0       1        1          13
0.61   12        0      0       1        1          13
0.62   12        0      0       1        1          13
0.63   12        0      0       1        1          13
0.64   12        0      0       1        1          13
0.65   12        0      0       1        1          13
0.66   12        0      0       1        1          13
0.67   12        0      0       1        1          13
0.68   12        0      0       1        1          13
0.69   12        0      0       1        1          13
0.70   12        0      0       1        1          13
0.71   12        0      0       1        1          13
0.72   12        0      0       1        1          13
0.73   12        0      0       1        1          13
0.74   12        0      0       1        1          13
0.75   12        0      0       1        1          13
0.76   12        0      0       1        1          13
0.77   12        0      0       2        0          14
0.78   12        0      0       2        0          14
0.79   12        0      0       2        0          14
0.80   12        0      0       2        0          14
0.81   11        0      1       2        0          13
0.82   11        0      1       2        0          13
0.83   11        0      1       2        0          13
0.84   10        0      2       2        0          12
0.85   6         0      6       2        0          8
0.86   5         0      7       2        0          7
0.87   4         0      8       2        0          6
0.88   3         0      9       2        0          5
0.89   1         0      11      2        0          3
0.90   0         0      12      2        0          2
0.91   0         0      12      2        0          2
0.92   0         0      12      2        0          2
0.93   0         0      12      2        0          2
0.94   0         0      12      2        0          2
0.95   0         0      12      2        0          2
```

All 14 posts are right between 0.77 and 0.80. Below that, post 12 is falsely accepted (its best wrong score is 0.7692). Above it, post 7 is missed (its correct score is 0.808). I chose **0.79**, near the middle, and committed it before looking at any held-out posts (see the commit order in `git log`). The confidence threshold stays at 0.60: every image except `hard_01` (0.10) scores 0.88 or higher, so it only separates that one image.

### After tuning, main eval set (tuned on these 14 posts, so this number is optimistic)
```
docker compose run --rm api python -m scripts.eval
                                                         
similarity threshold 0.79, confidence threshold 0.60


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
12    red fox      None           None           -      correct_refusal
13    red fox      fox_10.jpg     fox_10.jpg     0.864  correct
99    other        None           None           -      correct_refusal

top-1 precision:  12/12 = 100.0%   (wrong image: 0, no match: 0)
correct refusals: 2/2   (false accepts: 0)
```

### Held-out posts (5 new posts, scored once after the threshold was frozen)
```
docker compose run --rm api python -m scripts.eval --eval-file data/heldout_eval_set.json

imilarity threshold 0.79, confidence threshold 0.60

post  expected     correct        answer         sim    result
101   red fox      fox_02.jpg     fox_02.jpg     0.900  correct
102   dog          dog_04.jpg     dog_04.jpg     0.859  correct
103   bear         bear_05.jpg    bear_05.jpg    0.816  correct
104   deer         deer_03.jpg    deer_03.jpg    0.842  correct
105   bear         None           None           -      correct_refusal

top-1 precision:  4/4 = 100.0%   (wrong image: 0, no match: 0)
correct refusals: 1/1   (false accepts: 0)
```