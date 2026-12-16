
import boto3

AWS_REGION = "ap-southeast-2"

dynamodb = boto3.resource(
    "dynamodb",
    region_name=AWS_REGION
)

users_table = dynamodb.Table("TravelGoUsers")
bookings_table = dynamodb.Table("TravelGoBookings")


def test_connection():
    try:
        users_table.load()
        bookings_table.load()

        print("Connected to TravelGo DynamoDB tables successfully!")
        return True

    except Exception as error:
        print("DynamoDB connection failed:", error)
        return False


if __name__ == "__main__":
    test_connection()
