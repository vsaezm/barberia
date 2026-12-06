package com.example.notificaciones.repository;
import org.springframework.context.annotation.*;
import org.springframework.beans.factory.annotation.Value;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
@Configuration
@Profile("!docker-local")
public class AwsConfig {
    @Bean(destroyMethod="close")
    DynamoDbClient dynamo(@Value("${AWS_REGION:us-east-1}") String region) {
        return DynamoDbClient.builder().region(Region.of(region)).build();
    }
}
