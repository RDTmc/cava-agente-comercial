# #4 — Re-ranking de retrieval (experimento evaluado)

**Conclusión: no se adopta.** Se probó y se revirtió; la recuperación actual ya
ordena bien los documentos relevantes y la *precision* baja es un artefacto del
tamaño de los conjuntos esperados.

## Qué se probó

Re-ranking híbrido: recuperar candidatos amplios (top-12, umbral 0.9) y
reordenarlos con `0.7·similitud_vectorial + 0.3·Jaccard(query, documento)`,
quedándose con los 5 mejores.

## Medición (Golden de 166 casos)

| Métrica | Antes | Con re-ranking |
| --- | --- | --- |
| Context Precision | 0.220 | 0.215 |
| Context Recall | 0.917 | 0.907 |
| MRR | 0.850 | **0.861** |
| Golden % pasa | **100 %** | 98.2 % (multi_hop 13/14, negativa 30/32) |

## Por qué no mejora

1. **La precision está acotada por diseño.** Cada caso espera 1–2 documentos y se
   recuperan ~5–8; el máximo alcanzable de precision es ~0.2–0.4. No es una señal
   de mala recuperación.
2. **El MRR 0.85 ya indica buen orden**: el documento relevante suele estar en el
   top. Hay poco margen.
3. **Efecto colateral en el guardrail de dominio**: el retrieval amplio (umbral
   0.9) hace que consultas fuera de dominio encuentren algún documento con
   distancia < 0.7, lo que **desactiva** el rechazo y deja pasar 2 negativas.
4. **Recall**: al recortar a k=5 se perdía el segundo documento de algunos casos
   multi-hop.

## Decisión

Se mantiene la recuperación simple (`top-8` umbral 0.65 + fallback a umbral 0.9
cuando llegan menos de 3 documentos), que da recall 0.917, MRR 0.85 y Golden
100 %. El re-ranking se reconsiderará **solo si el corpus crece** (p. ej. >50
documentos), donde la precision/noise sí importa; en ese escenario se probará
MMR con un conjunto candidato mayor y un umbral que no colisione con el
guardrail de dominio.
