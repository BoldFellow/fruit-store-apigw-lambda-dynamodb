import json
import boto3
import os

sns = boto3.client('sns')
TOPIC_ARN = os.environ['SNS_TOPIC_ARN']
LOW_STOCK_THRESHOLD = int(os.environ.get('LOW_STOCK_THRESHOLD', 10))


def lambda_handler(event, context):
    """
    Processes DynamoDB Stream events from FruitsTable.

    DynamoDB Streams fire on every INSERT, MODIFY, and REMOVE event.
    Each event includes both the old image (before the change) and the
    new image (after the change), so we can compare them to detect
    meaningful state transitions — not just "the quantity changed", but
    specifically "the quantity crossed a threshold" or "hit zero".

    This distinction matters: we want one alert when stock drops below
    the threshold, not an alert on every subsequent order after that.

    DynamoDB delivers records in batches. We iterate through each one.
    """
    for record in event['Records']:
        event_type = record['eventName']  # INSERT | MODIFY | REMOVE

        # We only act on MODIFY events (quantity changes from orders/restocks).
        # INSERT = new fruit added; REMOVE = fruit deleted. Neither is a stock alert.
        if event_type != 'MODIFY':
            continue

        new_image = record['dynamodb'].get('NewImage', {})
        old_image = record['dynamodb'].get('OldImage', {})

        # DynamoDB Stream records use a typed attribute format:
        # e.g. {'N': '115'} for numbers, {'S': 'Mango'} for strings.
        # We extract the raw value from each typed wrapper.
        new_qty = int(new_image.get('quantity', {}).get('N', 0))
        old_qty = int(old_image.get('quantity', {}).get('N', 0))
        fruit_name = new_image.get('name', {}).get('S', 'Unknown fruit')

        # ---------------------------------------------------------------
        # OUT OF STOCK: quantity just hit zero.
        # This is the most urgent condition — publish immediately.
        # ---------------------------------------------------------------
        if new_qty == 0:
            publish_alert(
                subject=f'OUT OF STOCK: {fruit_name}',
                message=(
                    f'{fruit_name} is now OUT OF STOCK.\n\n'
                    f'Previous quantity: {old_qty}\n'
                    f'Current quantity:  0\n\n'
                    f'Action required: place a restock order immediately.'
                )
            )

        # ---------------------------------------------------------------
        # LOW STOCK: quantity crossed below the threshold (going down).
        #
        # The "old >= threshold AND new < threshold" check is the key.
        # It fires exactly once — when the level crosses the line downward.
        # Without this check, every subsequent order would trigger another
        # alert even though the manager was already warned.
        # ---------------------------------------------------------------
        elif new_qty < LOW_STOCK_THRESHOLD and old_qty >= LOW_STOCK_THRESHOLD:
            publish_alert(
                subject=f'LOW STOCK WARNING: {fruit_name}',
                message=(
                    f'{fruit_name} stock has fallen below the low-stock threshold.\n\n'
                    f'Threshold:         {LOW_STOCK_THRESHOLD}\n'
                    f'Previous quantity: {old_qty}\n'
                    f'Current quantity:  {new_qty}\n\n'
                    f'Consider placing a restock order soon.'
                )
            )


def publish_alert(subject, message):
    """Publishes a message to the SNS topic."""
    sns.publish(
        TopicArn=TOPIC_ARN,
        Subject=subject,
        Message=message
    )
    print(f'Alert published: {subject}')
