

  create or replace view `analytics`.`people_summary` 
  
    
  
  
    
    
  as (
    SELECT
    craft,
    count(*) AS people_count,
    max(_inserted_at) AS last_inserted_at
FROM analytics.people
GROUP BY craft
    
  )
      
      
                    -- end_of_sql
                    
                    