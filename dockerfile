FROM neo4j:ubi9

# Expose ports
EXPOSE 7474 7687

# Optional: install plugins
ENV NEO4J_PLUGINS='["apoc", "bloom"]'

CMD ["neo4j"]
