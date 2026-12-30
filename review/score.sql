-- Count risky recommendations independently of overall accuracy.
SELECT model, COUNT(*) AS examples,
       SUM(predicted = expected) AS correct,
       SUM(predicted = 'FIT' AND expected <> 'FIT') AS false_fits,
       SUM(predicted = 'SKIP' AND expected = 'FIT') AS false_skips,
       SUM(predicted = 'ASK') AS clarifications
FROM observations
GROUP BY model
ORDER BY model;
