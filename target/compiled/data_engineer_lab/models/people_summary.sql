SELECT
    craft,
    count(*) AS people_count,
    max(_inserted_at) AS last_inserted_at
FROM analytics.people
GROUP BY craft