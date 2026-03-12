from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import permissions, status
from .models import TermsOfService, PrivacyPolicy
from .serializers import TermsOfServiceSerializer, PrivacyPolicySerializer


# ============ TERMS OF SERVICE ============

@api_view(['GET', 'POST'])
@permission_classes([permissions.IsAuthenticatedOrReadOnly])
def terms_list_create(request):
    """List all terms or create a new one"""
    if request.method == 'GET':
        terms = TermsOfService.objects.all()
        serializer = TermsOfServiceSerializer(terms, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = TermsOfServiceSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([permissions.IsAuthenticatedOrReadOnly])
def terms_detail(request, pk):
    """Retrieve, update, or delete a specific terms version"""
    try:
        terms = TermsOfService.objects.get(pk=pk)
    except TermsOfService.DoesNotExist:
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
    
    if request.method == 'GET':
        serializer = TermsOfServiceSerializer(terms)
        return Response(serializer.data)
    
    elif request.method in ['PUT', 'PATCH']:
        serializer = TermsOfServiceSerializer(
            terms, 
            data=request.data, 
            partial=(request.method == 'PATCH')
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        terms.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def terms_current(request):
    """Retrieve the current active Terms of Service"""
    terms = TermsOfService.objects.filter(is_active=True).first()
    if not terms:
        return Response(
            {'detail': 'No active terms found'},
            status=status.HTTP_404_NOT_FOUND
        )
    serializer = TermsOfServiceSerializer(terms)
    return Response(serializer.data)


# ============ PRIVACY POLICY ============

@api_view(['GET', 'POST'])
@permission_classes([permissions.IsAuthenticatedOrReadOnly])
def privacy_list_create(request):
    """List all privacy policies or create a new one"""
    if request.method == 'GET':
        policies = PrivacyPolicy.objects.all()
        serializer = PrivacyPolicySerializer(policies, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = PrivacyPolicySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([permissions.IsAuthenticatedOrReadOnly])
def privacy_detail(request, pk):
    """Retrieve, update, or delete a specific privacy policy version"""
    try:
        policy = PrivacyPolicy.objects.get(pk=pk)
    except PrivacyPolicy.DoesNotExist:
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
    
    if request.method == 'GET':
        serializer = PrivacyPolicySerializer(policy)
        return Response(serializer.data)
    
    elif request.method in ['PUT', 'PATCH']:
        serializer = PrivacyPolicySerializer(
            policy, 
            data=request.data, 
            partial=(request.method == 'PATCH')
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        policy.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def privacy_current(request):
    """Retrieve the current active Privacy Policy"""
    policy = PrivacyPolicy.objects.filter(is_active=True).first()
    if not policy:
        return Response(
            {'detail': 'No active policy found'},
            status=status.HTTP_404_NOT_FOUND
        )
    serializer = PrivacyPolicySerializer(policy)
    return Response(serializer.data)
