import pika

connection = pika.BlockingConnection(
    pika.ConnectionParameters(host ='localhost')
)
channel = connection.channel()
channel.queue_declare(queue='my_queue_1')

for i in range(100):
    channel.basic_publish(exchange='', routing_key='my_queue_1', body=f'Message {i}')
    print(f"Sent 'Message {i}'")

connection.close()
