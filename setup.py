from setuptools import setup, find_packages

with open("requirements.txt") as f:
    install_requires = [line.strip() for line in f if line.strip() and not line.startswith("#")]

setup(
    name="one_composite_erp",
    version="0.0.1",
    description="Custom Garment Merchandising, Production Planning & Export Logistics Suite",
    author="One Composite Mills Ltd.",
    author_email="info@onecomposite.com",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=install_requires
)
