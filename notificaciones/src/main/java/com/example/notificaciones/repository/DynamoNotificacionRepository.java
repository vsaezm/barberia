package com.example.notificaciones.repository;
import com.example.notificaciones.model.Notificacion;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Repository;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
@Repository
@org.springframework.context.annotation.Profile("!docker-local")
public class DynamoNotificacionRepository implements NotificacionRepository {
    private final DynamoDbClient db;
    private final String table;
    public DynamoNotificacionRepository(DynamoDbClient db,@Value("${TABLE_NAME:barberia-notificaciones}") String table) {
        this.db=db; this.table=table;
    }
    public List<Notificacion> buscarPorCita(long citaId) {
        return db.queryPaginator(q -> q.tableName(table).indexName("CitaIndex")
            .keyConditionExpression("citaId = :id")
            .expressionAttributeValues(Map.of(":id",AttributeValue.fromN(Long.toString(citaId)))))
            .items().stream().map(x -> new Notificacion(x.get("eventId").s(),
                Long.parseLong(x.get("citaId").n()),x.get("estado").s(),x.get("procesadoEn").s())).toList();
    }
}
