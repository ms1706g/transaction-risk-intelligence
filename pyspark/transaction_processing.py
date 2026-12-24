"""Build typed transaction Parquet and strictly prior-hour account features."""
import argparse
import csv
import json
import logging
import os
import shutil
from pathlib import Path

from pyspark.sql import SparkSession, Window, functions as F, types as T

LOG = logging.getLogger(__name__)
SCHEMA = T.StructType([
    T.StructField("step", T.IntegerType()),
    T.StructField("type", T.StringType()),
    T.StructField("amount", T.DoubleType()),
    T.StructField("nameOrig", T.StringType()),
    T.StructField("oldbalanceOrg", T.DoubleType()),
    T.StructField("newbalanceOrig", T.DoubleType()),
    T.StructField("nameDest", T.StringType()),
    T.StructField("oldbalanceDest", T.DoubleType()),
    T.StructField("newbalanceDest", T.DoubleType()),
    T.StructField("isFraud", T.IntegerType()),
    T.StructField("isFlaggedFraud", T.IntegerType()),
])


def read_transactions(spark, path):
    """Check the source header before applying the explicit Spark schema."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle), [])
    if header != SCHEMA.fieldNames():
        raise ValueError(f"Unexpected CSV header: {header}")
    return (spark.read.option("header", "true").option("enforceSchema", "false")
            .option("mode", "FAILFAST").schema(SCHEMA).csv(path.resolve().as_posix()))


def add_prior_features(transactions):
    """Aggregate each origin and hour before computing strictly earlier history."""
    hourly = transactions.groupBy("nameOrig", "step").agg(
        F.count("*").alias("hour_count"),
        F.sum("amount").alias("hour_amount"),
    )
    ordered = Window.partitionBy("nameOrig").orderBy("step")
    recent = ordered.rangeBetween(-24, -1)
    lifetime = ordered.rowsBetween(Window.unboundedPreceding, -1)
    history = (hourly
        .withColumn("prior_24h_count", F.coalesce(F.sum("hour_count").over(recent), F.lit(0)))
        .withColumn("prior_24h_amount", F.coalesce(F.sum("hour_amount").over(recent), F.lit(0.0)))
        .withColumn("prior_all_count", F.coalesce(F.sum("hour_count").over(lifetime), F.lit(0)))
        .select("nameOrig", "step", "prior_24h_count", "prior_24h_amount", "prior_all_count"))
    return (transactions.join(history, ["nameOrig", "step"], "left")
        .withColumn("prior_24h_avg_amount", F.when(
            F.col("prior_24h_count") > 0, F.col("prior_24h_amount") / F.col("prior_24h_count")))
        .withColumn("amount_to_prior_avg", F.when(
            F.col("prior_24h_avg_amount") > 0, F.col("amount") / F.col("prior_24h_avg_amount"))))


def summarize(frame):
    """Return small, aggregated summaries without collecting transaction rows."""
    return [row.asDict() for row in frame.groupBy("type").agg(
        F.count("*").alias("transactions"),
        F.sum("isFraud").alias("fraud_labels"),
        F.sum(F.when(F.col("prior_24h_count") > 0, 1).otherwise(0)).alias("with_prior_24h"),
    ).orderBy("type").collect()]


def write_local_parquet(frame, output, part_name="part-00000.parquet", batch_size=10_000):
    """Stream Spark rows to a local Parquet file when Hadoop writes are unavailable."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    types = {T.IntegerType: pa.int32(), T.LongType: pa.int64(),
             T.DoubleType: pa.float64(), T.StringType: pa.string()}
    schema = pa.schema([pa.field(field.name, types[type(field.dataType)])
                        for field in frame.schema.fields])
    output.mkdir(parents=True, exist_ok=True)
    part = output / part_name
    if part.exists():
        raise FileExistsError(f"Output part already exists: {part}")
    with pq.ParquetWriter(part, schema, compression="snappy") as writer:
        batch = []
        for row in frame.toLocalIterator(prefetchPartitions=False):
            batch.append(row.asDict())
            if len(batch) >= batch_size:
                writer.write_table(pa.Table.from_pylist(batch, schema=schema))
                batch.clear()
        if batch:
            writer.write_table(pa.Table.from_pylist(batch, schema=schema))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-step", type=int, help="Optional inclusive upper step for a bounded run")
    parser.add_argument("--local-arrow", action="store_true",
                        help="Stream output through the driver to local Parquet using PyArrow")
    parser.add_argument("--buckets", type=int, default=1,
                        help="Process independent origin hash buckets sequentially with local Arrow")
    args = parser.parse_args()
    report_path = args.output.parent / (args.output.name + "_summary.json")
    if args.output.exists():
        raise FileExistsError("Output exists; choose a new directory")
    if report_path.exists():
        raise FileExistsError("Summary exists; choose a new output name")
    if args.max_step is not None and args.max_step < 1:
        raise ValueError("max-step must be positive")
    if args.buckets < 1 or (args.buckets > 1 and not args.local_arrow):
        raise ValueError("Multiple positive buckets require --local-arrow")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    builder = (SparkSession.builder.master("local[2]").appName("transaction-risk-processing")
               .config("spark.sql.shuffle.partitions", "8")
               .config("spark.ui.enabled", "false"))
    if os.getenv("SPARK_LOCAL_DIRS"):
        builder = builder.config("spark.local.dir", os.environ["SPARK_LOCAL_DIRS"])
    spark = builder.getOrCreate()
    try:
        frame = read_transactions(spark, args.input)
        if args.max_step is not None:
            frame = frame.filter(F.col("step") <= args.max_step)
        LOG.info("Writing transaction features to %s", args.output)
        if args.local_arrow:
            parts = []
            for bucket in range(args.buckets):
                if shutil.disk_usage(args.output.parent).free < 200 * 1024 * 1024:
                    raise OSError("Less than 200 MiB free; stopping before the next bucket")
                LOG.info("Processing origin bucket %s of %s", bucket + 1, args.buckets)
                subset = frame
                if args.buckets > 1:
                    subset = frame.filter(
                        F.pmod(F.xxhash64("nameOrig"), F.lit(args.buckets)) == bucket)
                part_name = f"part-{bucket:05d}.parquet"
                write_local_parquet(add_prior_features(subset), args.output, part_name)
                parts.append((args.output / part_name).resolve().as_posix())
                spark._jvm.java.lang.System.gc()
            materialized = parts
        else:
            features = add_prior_features(frame)
            features.write.mode("errorifexists").parquet(args.output.resolve().as_posix())
            materialized = [args.output.resolve().as_posix()]
        # Read the materialized output so the expensive window and join run only once.
        result = summarize(spark.read.parquet(*materialized))
        report = {"max_step": args.max_step, "buckets": args.buckets, "by_type": result}
        with report_path.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2)
            handle.write("\n")
        print(json.dumps(report, indent=2))
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
